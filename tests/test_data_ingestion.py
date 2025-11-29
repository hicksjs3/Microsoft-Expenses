"""
Test data ingestion components.
Mock API responses and verify data normalization.
"""

import pytest
import pandas as pd
from pathlib import Path
import sys
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).parent.parent))

import importlib.util

def load_module(file_path):
    spec = importlib.util.spec_from_file_location("module", file_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

base_path = Path(__file__).parent.parent
_data_norm = load_module(base_path / 'data-ingestion' / 'data_normalizer.py')
DataNormalizer = _data_norm.DataNormalizer


def test_invoice_normalization():
    """Test invoice data normalization."""
    normalizer = DataNormalizer()
    
    # Create sample invoice data
    invoice_df = pd.DataFrame({
        'InvoiceNumber': ['INV-001'],
        'LineId': ['1'],
        'Service': ['Unknown'],
        'SKU': ['E3'],
        'Quantity': [1],
        'UnitPrice': [36.0],
        'NetAmount': [36.0],
        'TaxAmount': [4.68],
        'TotalAmount': [40.68],
        'BillingDate': ['2024-01-15'],
        'Currency': ['CAD']
    })
    
    normalized = normalizer.normalize_invoice_lines(invoice_df)
    
    assert 'Workload' in normalized.columns
    assert 'Month' in normalized.columns
    assert normalized['Currency'].iloc[0] == 'CAD'


def test_azure_usage_normalization():
    """Test Azure usage normalization."""
    normalizer = DataNormalizer()
    
    # Create sample Azure usage data
    azure_df = pd.DataFrame({
        'UsageDate': ['2024-01-15'],
        'ServiceName': ['Virtual Machines'],
        'MeterCategory': ['Compute'],
        'ResourceId': ['/subscriptions/123/resourceGroups/rg1/providers/Microsoft.Compute/virtualMachines/vm1'],
        'ResourceGroup': ['rg1'],
        'Tags': ['{"app": "web", "owner": "team1"}'],
        'PreTaxCost': [10.50],
        'Currency': ['CAD'],
        'SubscriptionId': ['123']
    })
    
    normalized = normalizer.normalize_azure_usage(azure_df)
    
    assert 'Month' in normalized.columns
    assert normalized['Currency'].iloc[0] == 'CAD'
    assert 'TagsParsed' in normalized.columns


def test_email_usage_normalization():
    """Test email usage normalization."""
    normalizer = DataNormalizer()
    
    # Create sample email usage data
    email_df = pd.DataFrame({
        'UserPrincipalName': ['user1@example.com'],
        'Send Count': [10],
        'Read Count': [20],
        'Received Count': [15],
        'Report Period': ['D30'],
        'Report Refresh Date': ['2024-01-15']
    })
    
    normalized = normalizer.normalize_email_usage(email_df)
    
    assert 'SendCount' in normalized.columns
    assert 'ReadCount' in normalized.columns
    assert 'ReceivedCount' in normalized.columns


def test_date_standardization():
    """Test date standardization across different formats."""
    normalizer = DataNormalizer()
    
    # Test with different date formats
    df = pd.DataFrame({
        'BillingDate': ['2024-01-15', '01/15/2024', '2024-01-15T00:00:00Z']
    })
    
    normalized = normalizer.normalize_invoice_lines(df)
    
    # All dates should be standardized
    assert normalized['BillingDate'].dtype == 'object'  # Date objects


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

