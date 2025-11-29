"""
Collect M365 usage data from Microsoft Graph API.
Fetches Email, Teams, SharePoint, OneDrive usage reports and license information.
"""

import json
import base64
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional
import pandas as pd
import requests
from loguru import logger

from infra.auth_helper import AuthHelper
from infra.config_loader import load_config


class GraphUsageCollector:
    """Collects M365 usage data from Microsoft Graph API."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        self.config = load_config(config_path)
        self.auth_helper = AuthHelper(config_path)
        self.graph_base_url = "https://graph.microsoft.com/v1.0"
        self.token = None
        
    def _get_token(self) -> str:
        """Get and cache access token."""
        if not self.token:
            self.token = self.auth_helper.get_graph_token()
        return self.token
    
    def _make_graph_request(self, endpoint: str, params: Optional[Dict] = None) -> Dict[str, Any]:
        """Make a request to Microsoft Graph API."""
        token = self._get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        url = f"{self.graph_base_url}/{endpoint}"
        
        try:
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            logger.error(f"Graph API error for {endpoint}: {e}")
            if e.response.status_code == 429:  # Throttling
                retry_after = int(e.response.headers.get('Retry-After', 60))
                logger.warning(f"Rate limited. Waiting {retry_after} seconds...")
                import time
                time.sleep(retry_after)
                return self._make_graph_request(endpoint, params)
            raise
    
    def collect_email_usage(self, period: str = 'D30', output_path: Optional[str] = None) -> pd.DataFrame:
        """Collect email activity user detail report."""
        logger.info(f"Collecting email usage for period {period}")
        
        endpoint = f"reports/getEmailActivityUserDetail(period='{period}')"
        
        try:
            # Graph reports return CSV content
            response_data = self._make_graph_request(endpoint)
            
            # Parse CSV content
            if 'value' in response_data:
                # If returned as JSON array
                df = pd.DataFrame(response_data['value'])
            else:
                # If returned as CSV string, decode and parse
                csv_content = response_data.get('content', '')
                if csv_content:
                    import io
                    decoded = base64.b64decode(csv_content).decode('utf-8')
                    df = pd.read_csv(io.StringIO(decoded), skiprows=2)  # Skip header rows
                else:
                    logger.warning("No content in email usage response")
                    return pd.DataFrame()
            
            # Standardize column names
            column_mapping = {
                'User Principal Name': 'UserPrincipalName',
                'Send Count': 'SendCount',
                'Read Count': 'ReadCount',
                'Received Count': 'ReceivedCount',
                'Report Period': 'ReportPeriod',
                'Report Refresh Date': 'SnapshotDate'
            }
            
            df = df.rename(columns=column_mapping)
            
            # Ensure required columns exist
            required_cols = ['UserPrincipalName', 'SendCount', 'ReadCount', 'ReceivedCount']
            for col in required_cols:
                if col not in df.columns:
                    df[col] = 0
            
            # Add metadata
            if 'ReportPeriod' not in df.columns:
                df['ReportPeriod'] = period
            if 'SnapshotDate' not in df.columns:
                df['SnapshotDate'] = datetime.now().date()
            
            # Convert numeric columns
            numeric_cols = ['SendCount', 'ReadCount', 'ReceivedCount']
            for col in numeric_cols:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
            
            if output_path:
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                df.to_excel(output_path, index=False, sheet_name='EmailUsage')
                logger.info(f"Saved email usage to {output_path}")
            
            return df
            
        except Exception as e:
            logger.error(f"Error collecting email usage: {e}")
            return pd.DataFrame()
    
    def collect_teams_usage(self, period: str = 'D30', output_path: Optional[str] = None) -> pd.DataFrame:
        """Collect Teams user activity detail report."""
        logger.info(f"Collecting Teams usage for period {period}")
        
        endpoint = f"reports/getTeamsUserActivityUserDetail(period='{period}')"
        
        try:
            response_data = self._make_graph_request(endpoint)
            
            if 'value' in response_data:
                df = pd.DataFrame(response_data['value'])
            else:
                csv_content = response_data.get('content', '')
                if csv_content:
                    import io
                    decoded = base64.b64decode(csv_content).decode('utf-8')
                    df = pd.read_csv(io.StringIO(decoded), skiprows=2)
                else:
                    return pd.DataFrame()
            
            # Standardize columns
            column_mapping = {
                'User Principal Name': 'UserPrincipalName',
                'Chat Messages': 'ChatMessages',
                'Meetings Organized': 'MeetingsOrganized',
                'Calls': 'Calls',
                'Report Period': 'ReportPeriod',
                'Report Refresh Date': 'SnapshotDate'
            }
            
            df = df.rename(columns=column_mapping)
            
            # Ensure required columns
            required_cols = ['UserPrincipalName', 'ChatMessages', 'MeetingsOrganized', 'Calls']
            for col in required_cols:
                if col not in df.columns:
                    df[col] = 0
            
            if 'ReportPeriod' not in df.columns:
                df['ReportPeriod'] = period
            if 'SnapshotDate' not in df.columns:
                df['SnapshotDate'] = datetime.now().date()
            
            # Convert numeric columns
            numeric_cols = ['ChatMessages', 'MeetingsOrganized', 'Calls']
            for col in numeric_cols:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
            
            if output_path:
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                df.to_excel(output_path, index=False, sheet_name='TeamsUsage')
                logger.info(f"Saved Teams usage to {output_path}")
            
            return df
            
        except Exception as e:
            logger.error(f"Error collecting Teams usage: {e}")
            return pd.DataFrame()
    
    def collect_sharepoint_usage(self, period: str = 'D30', output_path: Optional[str] = None) -> pd.DataFrame:
        """Collect SharePoint site usage detail report."""
        logger.info(f"Collecting SharePoint usage for period {period}")
        
        endpoint = f"reports/getSharePointSiteUsageDetail(period='{period}')"
        
        try:
            response_data = self._make_graph_request(endpoint)
            
            if 'value' in response_data:
                df = pd.DataFrame(response_data['value'])
            else:
                csv_content = response_data.get('content', '')
                if csv_content:
                    import io
                    decoded = base64.b64decode(csv_content).decode('utf-8')
                    df = pd.read_csv(io.StringIO(decoded), skiprows=2)
                else:
                    return pd.DataFrame()
            
            # Standardize columns
            column_mapping = {
                'Site Id': 'SiteId',
                'File Count': 'FileCount',
                'Active Users': 'ActiveUsers',
                'Report Period': 'ReportPeriod',
                'Report Refresh Date': 'SnapshotDate'
            }
            
            df = df.rename(columns=column_mapping)
            
            # Ensure required columns
            if 'SiteId' not in df.columns:
                df['SiteId'] = ''
            if 'FileCount' not in df.columns:
                df['FileCount'] = 0
            if 'ActiveUsers' not in df.columns:
                df['ActiveUsers'] = 0
            
            if 'ReportPeriod' not in df.columns:
                df['ReportPeriod'] = period
            if 'SnapshotDate' not in df.columns:
                df['SnapshotDate'] = datetime.now().date()
            
            # Convert numeric columns
            numeric_cols = ['FileCount', 'ActiveUsers']
            for col in numeric_cols:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
            
            if output_path:
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                df.to_excel(output_path, index=False, sheet_name='SharePointUsage')
                logger.info(f"Saved SharePoint usage to {output_path}")
            
            return df
            
        except Exception as e:
            logger.error(f"Error collecting SharePoint usage: {e}")
            return pd.DataFrame()
    
    def collect_onedrive_usage(self, period: str = 'D30', output_path: Optional[str] = None) -> pd.DataFrame:
        """Collect OneDrive usage account detail report."""
        logger.info(f"Collecting OneDrive usage for period {period}")
        
        endpoint = f"reports/getOneDriveUsageAccountDetail(period='{period}')"
        
        try:
            response_data = self._make_graph_request(endpoint)
            
            if 'value' in response_data:
                df = pd.DataFrame(response_data['value'])
            else:
                csv_content = response_data.get('content', '')
                if csv_content:
                    import io
                    decoded = base64.b64decode(csv_content).decode('utf-8')
                    df = pd.read_csv(io.StringIO(decoded), skiprows=2)
                else:
                    return pd.DataFrame()
            
            # Standardize columns
            column_mapping = {
                'User Principal Name': 'UserPrincipalName',
                'Active File Count': 'ActiveFileCount',
                'Storage Used (Byte)': 'StorageUsedBytes',
                'Report Period': 'ReportPeriod',
                'Report Refresh Date': 'SnapshotDate'
            }
            
            df = df.rename(columns=column_mapping)
            
            # Convert bytes to GB
            if 'StorageUsedBytes' in df.columns:
                df['StorageUsedGB'] = pd.to_numeric(df['StorageUsedBytes'], errors='coerce') / (1024**3)
            elif 'Storage Used (GB)' in df.columns:
                df['StorageUsedGB'] = pd.to_numeric(df['Storage Used (GB)'], errors='coerce')
            else:
                df['StorageUsedGB'] = 0
            
            # Ensure required columns
            if 'UserPrincipalName' not in df.columns:
                df['UserPrincipalName'] = ''
            if 'ActiveFileCount' not in df.columns:
                df['ActiveFileCount'] = 0
            
            if 'ReportPeriod' not in df.columns:
                df['ReportPeriod'] = period
            if 'SnapshotDate' not in df.columns:
                df['SnapshotDate'] = datetime.now().date()
            
            # Convert numeric columns
            if 'ActiveFileCount' in df.columns:
                df['ActiveFileCount'] = pd.to_numeric(df['ActiveFileCount'], errors='coerce').fillna(0)
            
            if output_path:
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                df.to_excel(output_path, index=False, sheet_name='OneDriveUsage')
                logger.info(f"Saved OneDrive usage to {output_path}")
            
            return df
            
        except Exception as e:
            logger.error(f"Error collecting OneDrive usage: {e}")
            return pd.DataFrame()
    
    def collect_licenses(self, output_path: Optional[str] = None) -> pd.DataFrame:
        """Collect subscribed SKUs (license inventory)."""
        logger.info("Collecting license inventory")
        
        endpoint = "subscribedSkus"
        
        try:
            response_data = self._make_graph_request(endpoint)
            skus = response_data.get('value', [])
            
            # Get users with assigned licenses
            licenses_data = []
            for sku in skus:
                sku_id = sku.get('skuId')
                sku_part_number = sku.get('skuPartNumber', '')
                
                # Get users with this SKU assigned
                users_endpoint = f"users?$filter=assignedLicenses/any(x:x/skuId eq {sku_id})&$select=userPrincipalName,assignedLicenses"
                users_response = self._make_graph_request(users_endpoint)
                users = users_response.get('value', [])
                
                for user in users:
                    licenses_data.append({
                        'UserPrincipalName': user.get('userPrincipalName', ''),
                        'AssignedSKUs': sku_part_number,
                        'SkuId': sku_id,
                        'SnapshotDate': datetime.now().date()
                    })
            
            df = pd.DataFrame(licenses_data)
            
            if output_path:
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                df.to_excel(output_path, index=False, sheet_name='Licenses')
                logger.info(f"Saved licenses to {output_path}")
            
            return df
            
        except Exception as e:
            logger.error(f"Error collecting licenses: {e}")
            return pd.DataFrame()
    
    def collect_all_usage(self, output_dir: Optional[str] = None) -> Dict[str, pd.DataFrame]:
        """Collect all usage reports."""
        if output_dir is None:
            output_dir = Path(self.config.get('local_data_path', './data'))
        else:
            output_dir = Path(output_dir)
        
        output_dir.mkdir(parents=True, exist_ok=True)
        
        results = {}
        
        # Collect all reports
        results['email'] = self.collect_email_usage(
            output_path=output_dir / 'EmailUsage.xlsx'
        )
        results['teams'] = self.collect_teams_usage(
            output_path=output_dir / 'TeamsUsage.xlsx'
        )
        results['sharepoint'] = self.collect_sharepoint_usage(
            output_path=output_dir / 'SharePointUsage.xlsx'
        )
        results['onedrive'] = self.collect_onedrive_usage(
            output_path=output_dir / 'OneDriveUsage.xlsx'
        )
        results['licenses'] = self.collect_licenses(
            output_path=output_dir / 'Licenses.xlsx'
        )
        
        logger.info("Completed all usage collection")
        return results


def main():
    """Main entry point."""
    collector = GraphUsageCollector()
    results = collector.collect_all_usage()
    
    for name, df in results.items():
        print(f"{name}: {len(df)} rows")
        if len(df) > 0:
            print(df.head())


if __name__ == "__main__":
    main()

