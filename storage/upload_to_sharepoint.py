"""
Upload xlsx files to SharePoint document library.
Maintains folder structure and handles file versioning.
"""

import os
import base64
import json
from pathlib import Path
from typing import List, Optional, Dict
import requests
from loguru import logger

from infra.auth_helper import AuthHelper
from infra.config_loader import load_config


class SharePointUploader:
    """Uploads files to SharePoint document library."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        self.config = load_config(config_path)
        self.auth_helper = AuthHelper(config_path)
        self.graph_base_url = "https://graph.microsoft.com/v1.0"
        self.site_url = self.config.get('sharepoint_site_url', '')
        self.library = self.config.get('sharepoint_library', 'Documents')
        self.token = None
        
        if not self.site_url:
            logger.warning("SharePoint site URL not configured")
    
    def _get_token(self) -> str:
        """Get and cache access token."""
        if not self.token:
            self.token = self.auth_helper.get_graph_token()
        return self.token
    
    def _decode_token_scopes(self, token: str) -> List[str]:
        """Decode JWT token to extract scopes (for debugging)."""
        try:
            # JWT tokens have three parts: header.payload.signature
            parts = token.split('.')
            if len(parts) != 3:
                return []
            
            # Decode payload (add padding if needed)
            payload = parts[1]
            padding = len(payload) % 4
            if padding:
                payload += '=' * (4 - padding)
            
            decoded = base64.urlsafe_b64decode(payload)
            token_data = json.loads(decoded)
            scopes = token_data.get('scp', '').split() if isinstance(token_data.get('scp'), str) else token_data.get('scp', [])
            return scopes if isinstance(scopes, list) else []
        except Exception as e:
            logger.debug(f"Could not decode token: {e}")
            return []
    
    def _get_site_id(self) -> Optional[str]:
        """Get SharePoint site ID from URL."""
        if not self.site_url:
            return None
        
        token = self._get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        # Extract site path from URL
        # e.g., https://tenant.sharepoint.com/sites/Finance -> /sites/Finance
        try:
            from urllib.parse import urlparse, quote
            parsed = urlparse(self.site_url)
            site_path = parsed.path
            
            # Method 1: Try direct site access by hostname and path
            # Format: /sites/{hostname}:/{server-relative-path}
            url = f"{self.graph_base_url}/sites/{parsed.netloc}:{site_path}"
            logger.debug(f"Attempting to get site ID from: {url}")
            
            # Check token scopes for debugging
            token_scopes = self._decode_token_scopes(token)
            if token_scopes:
                logger.debug(f"Token scopes: {', '.join(token_scopes)}")
                if 'Sites.ReadWrite.All' not in ' '.join(token_scopes) and 'Sites.Read.All' not in ' '.join(token_scopes):
                    logger.warning("Token may not have Sites.ReadWrite.All or Sites.Read.All permission")
            
            try:
                response = requests.get(url, headers=headers)
                response.raise_for_status()
                site_data = response.json()
                site_id = site_data.get('id')
                if site_id:
                    logger.info(f"Successfully retrieved site ID: {site_id}")
                    return site_id
            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 403:
                    logger.error(f"403 Forbidden accessing site: {url}")
                    logger.error("Possible causes:")
                    logger.error("  1. Token doesn't have Sites.ReadWrite.All or Sites.Read.All permission")
                    logger.error("     → Solution: Re-authenticate and grant SharePoint permissions")
                    logger.error("  2. User account doesn't have access to this SharePoint site")
                    logger.error("     → Solution: Ensure user is a member/owner of the site")
                    logger.error("  3. Site URL format may be incorrect")
                    logger.error(f"     → Current URL: {self.site_url}")
                    logger.error(f"     → Parsed hostname: {parsed.netloc}")
                    logger.error(f"     → Parsed path: {site_path}")
                    
                    # Try to get more details from the error response
                    try:
                        error_data = e.response.json()
                        error_code = error_data.get('error', {}).get('code', 'Unknown')
                        error_message = error_data.get('error', {}).get('message', 'No message')
                        logger.error(f"   Error code: {error_code}")
                        logger.error(f"   Error message: {error_message}")
                    except:
                        logger.debug(f"Response text: {e.response.text[:500]}")
                    
                    # Method 2: Try accessing root site first (may help diagnose permission issues)
                    logger.info("Attempting alternative: checking root site access...")
                    try:
                        root_url = f"{self.graph_base_url}/sites/{parsed.netloc}"
                        root_response = requests.get(root_url, headers=headers)
                        if root_response.status_code == 200:
                            logger.info("✓ Can access root site - permissions are working")
                            logger.info("  The issue is likely with the specific site path or site access")
                        else:
                            logger.warning(f"  Root site also returned {root_response.status_code}")
                    except Exception as root_error:
                        logger.debug(f"Root site check failed: {root_error}")
                    
                    logger.error("\nTo resolve this issue:")
                    logger.error("1. Verify the SharePoint site URL is correct and accessible in a browser")
                    logger.error("2. Ensure you're signed in with an account that has access to the site")
                    logger.error("3. Re-run the authentication and grant all requested permissions")
                    logger.error("4. If using a service account, ensure it's added as a site member/owner")
                
                # Re-raise if not a 403 or if alternative methods failed
                raise
            
        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP error getting site ID: {e.response.status_code} - {e.response.text}")
            return None
        except Exception as e:
            logger.error(f"Error getting site ID: {e}")
            import traceback
            logger.debug(traceback.format_exc())
            return None
    
    def _get_drive_id(self, site_id: str) -> Optional[str]:
        """Get drive (document library) ID."""
        token = self._get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        try:
            # List drives for the site
            url = f"{self.graph_base_url}/sites/{site_id}/drives"
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            drives = response.json().get('value', [])
            
            # Find the drive matching the library name
            for drive in drives:
                if drive.get('name', '').lower() == self.library.lower():
                    return drive.get('id')
            
            # If not found, use the first drive
            if drives:
                return drives[0].get('id')
            
            return None
        except Exception as e:
            logger.error(f"Error getting drive ID: {e}")
            return None
    
    def _ensure_folder(self, site_id: str, drive_id: str, folder_path: str) -> Optional[str]:
        """Ensure folder exists and return its item ID."""
        token = self._get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        # Split folder path into segments
        segments = [s for s in folder_path.split('/') if s]
        
        current_item_id = 'root'
        
        for segment in segments:
            # Check if folder exists
            url = f"{self.graph_base_url}/drives/{drive_id}/items/{current_item_id}/children"
            params = {"$filter": f"name eq '{segment}' and folder ne null"}
            
            try:
                response = requests.get(url, headers=headers, params=params)
                response.raise_for_status()
                items = response.json().get('value', [])
                
                if items:
                    current_item_id = items[0].get('id')
                else:
                    # Create folder
                    create_url = f"{self.graph_base_url}/drives/{drive_id}/items/{current_item_id}/children"
                    folder_data = {
                        "name": segment,
                        "folder": {},
                        "@microsoft.graph.conflictBehavior": "rename"
                    }
                    create_response = requests.post(create_url, headers=headers, json=folder_data)
                    create_response.raise_for_status()
                    current_item_id = create_response.json().get('id')
            except Exception as e:
                logger.error(f"Error ensuring folder {segment}: {e}")
                return None
        
        return current_item_id
    
    def upload_file(self, local_path: str, remote_folder: str, filename: Optional[str] = None) -> bool:
        """Upload a file to SharePoint."""
        if not self.site_url:
            logger.error("SharePoint site URL not configured")
            return False
        
        local_file = Path(local_path)
        if not local_file.exists():
            logger.error(f"File not found: {local_path}")
            return False
        
        if filename is None:
            filename = local_file.name
        
        try:
            site_id = self._get_site_id()
            if not site_id:
                logger.error("Could not get site ID")
                return False
            
            drive_id = self._get_drive_id(site_id)
            if not drive_id:
                logger.error("Could not get drive ID")
                return False
            
            # Ensure folder exists
            parent_item_id = self._ensure_folder(site_id, drive_id, remote_folder)
            if not parent_item_id:
                parent_item_id = 'root'
            
            # Upload file
            token = self._get_token()
            headers = {
                "Authorization": f"Bearer {token}",
            }
            
            # Read file content
            with open(local_file, 'rb') as f:
                file_content = f.read()
            
            # Upload using simple upload (for files < 4MB)
            # For larger files, would need to use upload session
            upload_url = f"{self.graph_base_url}/drives/{drive_id}/items/{parent_item_id}:/{filename}:/content"
            
            response = requests.put(
                upload_url,
                headers=headers,
                data=file_content
            )
            response.raise_for_status()
            
            logger.info(f"Uploaded {filename} to {remote_folder}")
            return True
            
        except Exception as e:
            logger.error(f"Error uploading file {local_path}: {e}")
            return False
    
    def upload_data_files(self, data_dir: str) -> Dict[str, bool]:
        """Upload all data files to SharePoint according to folder structure."""
        data_path = Path(data_dir)
        folders = self.config.get('sharepoint_folders', {})
        
        results = {}
        
        # Map files to folders
        file_mappings = {
            'InvoiceLines.xlsx': folders.get('invoices', 'Data/Invoices'),
            'AzureUsage.xlsx': folders.get('azure', 'Data/Azure'),
            'EmailUsage.xlsx': folders.get('usage', 'Data/Usage'),
            'TeamsUsage.xlsx': folders.get('usage', 'Data/Usage'),
            'SharePointUsage.xlsx': folders.get('usage', 'Data/Usage'),
            'OneDriveUsage.xlsx': folders.get('usage', 'Data/Usage'),
            'PSTNCallRecords.xlsx': folders.get('usage', 'Data/Usage'),
            'Licenses.xlsx': folders.get('usage', 'Data/Usage')
        }
        
        for filename, folder in file_mappings.items():
            file_path = data_path / filename
            if file_path.exists():
                success = self.upload_file(str(file_path), folder, filename)
                results[filename] = success
            else:
                logger.warning(f"File not found: {file_path}")
                results[filename] = False
        
        return results
    
    def upload_recommendations(self, recommendations_dir: str) -> Dict[str, bool]:
        """Upload recommendation files to SharePoint."""
        rec_path = Path(recommendations_dir)
        folder = self.config.get('sharepoint_folders', {}).get('recommendations', 'Data/Recommendations')
        
        results = {}
        
        # Upload all xlsx files in recommendations directory
        for file_path in rec_path.glob('*.xlsx'):
            success = self.upload_file(str(file_path), folder, file_path.name)
            results[file_path.name] = success
        
        return results
    
    def upload_report(self, report_path: str) -> bool:
        """Upload PDF report to SharePoint."""
        folder = self.config.get('sharepoint_folders', {}).get('reports', 'Reports')
        return self.upload_file(report_path, folder)


def main():
    """Main entry point."""
    uploader = SharePointUploader()
    
    # Test upload
    if uploader.site_url:
        results = uploader.upload_data_files('./data')
        for filename, success in results.items():
            print(f"{filename}: {'Success' if success else 'Failed'}")
    else:
        print("SharePoint site URL not configured")


if __name__ == "__main__":
    main()

