"""
Authentication helper for Microsoft Graph and Azure APIs.
Handles delegated authentication with admin account.
"""

import os
import yaml
from pathlib import Path
from typing import Optional
from msal import PublicClientApplication, SerializableTokenCache
from azure.identity import InteractiveBrowserCredential, DefaultAzureCredential
from loguru import logger
import threading

# Shared token cache across all AuthHelper instances
_shared_cache_file = Path(__file__).parent.parent / '.token_cache.json'
_shared_token_cache = None
_cache_lock = threading.Lock()

def _get_shared_cache():
    """Get or create shared token cache instance."""
    global _shared_token_cache
    if _shared_token_cache is None:
        with _cache_lock:
            if _shared_token_cache is None:
                _shared_token_cache = SerializableTokenCache()
                # Load existing cache if it exists
                if _shared_cache_file.exists():
                    try:
                        with open(_shared_cache_file, 'r') as f:
                            _shared_token_cache.deserialize(f.read())
                    except Exception as e:
                        logger.debug(f"Could not load token cache: {e}")
    return _shared_token_cache

def _save_shared_cache():
    """Save shared token cache to disk."""
    global _shared_token_cache
    if _shared_token_cache and _shared_token_cache.has_state_changed:
        with _cache_lock:
            try:
                with open(_shared_cache_file, 'w') as f:
                    f.write(_shared_token_cache.serialize())
            except Exception as e:
                logger.warning(f"Could not save token cache: {e}")


class AuthHelper:
    """Handles authentication for Microsoft Graph and Azure APIs."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        if config_path is None:
            config_path = Path(__file__).parent / "config.yaml"
        
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.tenant_id = self.config.get('tenant_id') or os.getenv('TENANT_ID')
        self.client_id = self.config.get('client_id') or os.getenv('CLIENT_ID', '14d82eec-204b-4c2f-b7e8-296a70dab67e')  # Microsoft Graph PowerShell client ID
        self.admin_email = self.config.get('admin_email', 'jhicks.admin@sensortechcanada.com')
        
        # Graph API scopes - Core scopes for basic functionality
        self.graph_scopes = [
            "https://graph.microsoft.com/Reports.Read.All",
            "https://graph.microsoft.com/Directory.Read.All",
            "https://graph.microsoft.com/Sites.ReadWrite.All",  # ReadWrite for uploads
            "https://graph.microsoft.com/Mail.Read",  # For reading own mailbox
            "https://graph.microsoft.com/User.Read"
        ]
        
        # Optional scopes that may require admin consent
        self.optional_scopes = [
            "https://graph.microsoft.com/CallRecords.Read.All"  # Requires admin consent
        ]
        
        # Use shared token cache across all AuthHelper instances
        self.token_cache = _get_shared_cache()
    
    def get_graph_token(self, include_call_records: bool = False) -> str:
        """Get access token for Microsoft Graph API using delegated authentication.
        
        Args:
            include_call_records: If True, include CallRecords.Read.All scope (requires admin consent)
        """
        # Build scopes list
        scopes = self.graph_scopes.copy()
        if include_call_records:
            scopes.extend(self.optional_scopes)
        
        # Create app with persistent cache
        app = PublicClientApplication(
            client_id=self.client_id,
            authority=f"https://login.microsoftonline.com/{self.tenant_id or 'common'}",
            token_cache=self.token_cache
        )
        
        # Try to get token from cache first - check for matching account
        accounts = app.get_accounts()
        matching_account = None
        
        # First try exact match
        for account in accounts:
            if account.get('username', '').lower() == self.admin_email.lower():
                matching_account = account
                break
        
        # If no exact match, try matching by base username (before @) for same user with different aliases
        if not matching_account:
            target_base = self.admin_email.split('@')[0].lower()
            for account in accounts:
                account_username = account.get('username', '').lower()
                account_base = account_username.split('@')[0].lower()
                # Check if base usernames match (e.g., "jhicks" matches "jhicks.admin")
                if target_base == account_base or target_base in account_base or account_base in target_base:
                    matching_account = account
                    logger.debug(f"Found cached account for {account_username} (matches {self.admin_email})")
                    break
        
        if matching_account:
            result = app.acquire_token_silent(scopes, account=matching_account)
            if result and "access_token" in result:
                _save_shared_cache()
                logger.debug("Using cached token - no sign-in required")
                return result["access_token"]
        
        # Interactive login - prompt for specific account (only if cache miss)
        logger.info(f"Please sign in as: {self.admin_email}")
        logger.info("A browser window will open for authentication.")
        logger.info("This sign-in will be cached for the entire session - you won't need to sign in again.")
        try:
            result = app.acquire_token_interactive(scopes=scopes, prompt="select_account")
        except Exception as e:
            # If CallRecords scope fails, try without it
            if include_call_records and "CallRecords" in str(e):
                logger.warning("CallRecords.Read.All scope not available, trying without it")
                result = app.acquire_token_interactive(scopes=self.graph_scopes, prompt="select_account")
            else:
                raise
        
        if "access_token" in result:
            _save_shared_cache()
            logger.info("✓ Authentication successful - token cached for session")
            return result["access_token"]
        else:
            error = result.get("error_description", result.get("error", "Unknown error"))
            raise Exception(f"Failed to acquire token: {error}")
    
    def get_azure_credential(self):
        """Get Azure credential for Cost Management API."""
        try:
            # Try DefaultAzureCredential first (works with Azure CLI login)
            return DefaultAzureCredential()
        except Exception:
            # Fall back to interactive browser credential
            logger.info("Using interactive browser authentication for Azure")
            return InteractiveBrowserCredential(
                tenant_id=self.tenant_id,
                client_id=self.client_id
            )

