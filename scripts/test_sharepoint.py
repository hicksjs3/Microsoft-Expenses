"""
Test script to verify SharePoint site connectivity and authentication.
"""

import sys
import warnings
from pathlib import Path
import importlib.util

# Suppress urllib3 OpenSSL warning BEFORE any imports (harmless compatibility warning)
warnings.filterwarnings('ignore', message='.*urllib3.*OpenSSL.*')
warnings.filterwarnings('ignore', category=UserWarning, module='urllib3')

base_path = Path(__file__).parent.parent
sys.path.insert(0, str(base_path))

def load_module(file_path):
    """Load a Python module from a file path."""
    spec = importlib.util.spec_from_file_location("module", file_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

# Load modules
_config_loader = load_module(base_path / 'infra' / 'config_loader.py')
load_config = _config_loader.load_config

_auth_helper = load_module(base_path / 'infra' / 'auth_helper.py')
AuthHelper = _auth_helper.AuthHelper

_sharepoint = load_module(base_path / 'storage' / 'upload_to_sharepoint.py')
SharePointUploader = _sharepoint.SharePointUploader

def test_configuration():
    """Test configuration loading."""
    print("=" * 60)
    print("Testing Configuration")
    print("=" * 60)
    
    try:
        config = load_config()
        print(f"✓ Configuration loaded successfully")
        print(f"  Tenant ID: {config.get('tenant_id', 'Not set')}")
        print(f"  SharePoint Site: {config.get('sharepoint_site_url', 'Not set')}")
        print(f"  Admin Email: {config.get('admin_email', 'Not set')}")
        return config
    except Exception as e:
        print(f"✗ Configuration error: {e}")
        return None

def test_authentication():
    """Test Microsoft Graph authentication."""
    print("\n" + "=" * 60)
    print("Testing Authentication")
    print("=" * 60)
    
    try:
        auth_helper = AuthHelper()
        print("Requesting authentication...")
        print("You will be prompted to authenticate in your browser.")
        token = auth_helper.get_graph_token()
        print(f"✓ Authentication successful")
        print(f"  Token length: {len(token)} characters")
        return True
    except Exception as e:
        print(f"✗ Authentication error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_sharepoint_connection():
    """Test SharePoint site connection."""
    print("\n" + "=" * 60)
    print("Testing SharePoint Connection")
    print("=" * 60)
    
    try:
        uploader = SharePointUploader()
        
        if not uploader.site_url:
            print("✗ SharePoint site URL not configured")
            return False
        
        print(f"SharePoint Site URL: {uploader.site_url}")
        print("Attempting to get site ID...")
        
        site_id = uploader._get_site_id()
        if site_id:
            print(f"✓ Successfully connected to SharePoint")
            print(f"  Site ID: {site_id}")
            
            # Try to get drive ID
            drive_id = uploader._get_drive_id(site_id)
            if drive_id:
                print(f"✓ Successfully accessed document library")
                print(f"  Drive ID: {drive_id}")
                return True
            else:
                print("⚠ Could not access document library")
                return False
        else:
            print("✗ Could not get site ID. Check permissions and URL.")
            return False
            
    except Exception as e:
        print(f"✗ SharePoint connection error: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all tests."""
    print("\nMicrosoft Cost Analytics - SharePoint Connection Test\n")
    
    # Test configuration
    config = test_configuration()
    if not config:
        print("\n✗ Configuration test failed. Cannot continue.")
        return False
    
    # Test authentication
    auth_success = test_authentication()
    if not auth_success:
        print("\n✗ Authentication test failed. Cannot continue.")
        return False
    
    # Test SharePoint connection
    sharepoint_success = test_sharepoint_connection()
    
    # Summary
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    print(f"Configuration: {'✓ PASS' if config else '✗ FAIL'}")
    print(f"Authentication: {'✓ PASS' if auth_success else '✗ FAIL'}")
    print(f"SharePoint Connection: {'✓ PASS' if sharepoint_success else '✗ FAIL'}")
    
    if config and auth_success and sharepoint_success:
        print("\n✓ All tests passed! System is ready to use.")
        return True
    else:
        print("\n✗ Some tests failed. Please review the errors above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

