"""
Configuration loader utility.
"""

import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional


def load_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """Load configuration from YAML file."""
    if config_path is None:
        config_path = Path(__file__).parent / "config.yaml"
    
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    
    # Override with environment variables if present
    if os.getenv('TENANT_ID'):
        config['tenant_id'] = os.getenv('TENANT_ID')
    if os.getenv('SHAREPOINT_SITE_URL'):
        config['sharepoint_site_url'] = os.getenv('SHAREPOINT_SITE_URL')
    if os.getenv('AZURE_SUBSCRIPTION_IDS'):
        config['azure_subscription_ids'] = os.getenv('AZURE_SUBSCRIPTION_IDS').split(',')
    
    return config

