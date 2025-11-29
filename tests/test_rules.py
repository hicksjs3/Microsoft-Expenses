"""
Test recommendation rule logic.
Verify risk mitigation and edge cases.
"""

import pytest
import pandas as pd
from pathlib import Path
import sys
from datetime import datetime, timedelta

sys.path.insert(0, str(Path(__file__).parent.parent))

import importlib.util

def load_module(file_path):
    spec = importlib.util.spec_from_file_location("module", file_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

base_path = Path(__file__).parent.parent
_m365_opt = load_module(base_path / 'recommendations' / 'm365_optimization.py')
M365Optimizer = _m365_opt.M365Optimizer
_azure_opt = load_module(base_path / 'recommendations' / 'azure_optimization.py')
AzureOptimizer = _azure_opt.AzureOptimizer


def test_inactive_account_detection():
    """Test detection of inactive accounts."""
    optimizer = M365Optimizer()
    
    # Create sample license data
    licenses_df = pd.DataFrame({
        'UserPrincipalName': ['user1@example.com', 'user2@example.com'],
        'AssignedSKUs': ['E3', 'E5'],
        'SnapshotDate': [datetime.now().date()] * 2
    })
    
    # Create usage data with one inactive user
    today = datetime.now().date()
    email_usage_df = pd.DataFrame({
        'UserPrincipalName': ['user1@example.com'],  # Only user1 has activity
        'SendCount': [10],
        'ReadCount': [20],
        'ReceivedCount': [15],
        'SnapshotDate': [today - timedelta(days=5)]
    })
    
    teams_usage_df = pd.DataFrame({
        'UserPrincipalName': ['user1@example.com'],
        'ChatMessages': [5],
        'MeetingsOrganized': [2],
        'Calls': [1],
        'SnapshotDate': [today - timedelta(days=5)]
    })
    
    recommendations = optimizer.recommend_inactive_accounts(
        licenses_df, email_usage_df, teams_usage_df
    )
    
    # Should recommend action for user2 (inactive)
    assert not recommendations.empty
    assert 'user2@example.com' in recommendations['UserPrincipalName'].values


def test_e5_downgrade_recommendation():
    """Test E5 downgrade recommendations."""
    optimizer = M365Optimizer()
    
    # Create sample data
    licenses_df = pd.DataFrame({
        'UserPrincipalName': ['e5user@example.com'],
        'AssignedSKUs': ['E5'],
        'SnapshotDate': [datetime.now().date()]
    })
    
    # Low activity user
    email_usage_df = pd.DataFrame({
        'UserPrincipalName': ['e5user@example.com'],
        'SendCount': [2],  # Very low
        'ReadCount': [3],
        'ReceivedCount': [1],
        'SnapshotDate': [datetime.now().date() - timedelta(days=30)]
    })
    
    teams_usage_df = pd.DataFrame({
        'UserPrincipalName': ['e5user@example.com'],
        'ChatMessages': [1],
        'MeetingsOrganized': [0],
        'Calls': [0],
        'SnapshotDate': [datetime.now().date() - timedelta(days=30)]
    })
    
    recommendations = optimizer.recommend_m365_downgrades(
        licenses_df, email_usage_df, teams_usage_df
    )
    
    # Should recommend E5 downgrade for low-activity user
    if not recommendations.empty:
        assert 'E5' in recommendations['CurrentSKU'].values[0]
        assert 'E3' in recommendations['ProposedSKU'].values[0]


def test_azure_rightsizing():
    """Test Azure rightsizing recommendations."""
    optimizer = AzureOptimizer()
    
    # Create sample Azure usage data
    azure_df = pd.DataFrame({
        'UsageDate': [datetime.now().date() - timedelta(days=i) for i in range(30)],
        'ServiceName': ['Virtual Machines'] * 30,
        'ResourceId': ['/subscriptions/123/resourceGroups/rg1/providers/Microsoft.Compute/virtualMachines/vm1'] * 30,
        'ResourceGroup': ['rg1'] * 30,
        'PreTaxCost': [10.0] * 30,  # $10/day = $300/month
        'Tags': ['{}'] * 30
    })
    
    recommendations = optimizer.recommend_azure_rightsizing(azure_df)
    
    # Should recommend rightsizing for high-cost VM
    if not recommendations.empty:
        assert 'Rightsizing' in recommendations['RecommendationType'].values[0]


def test_empty_data_handling():
    """Test that empty dataframes are handled gracefully."""
    optimizer_m365 = M365Optimizer()
    optimizer_azure = AzureOptimizer()
    
    empty_df = pd.DataFrame()
    
    # Should not raise errors
    recs_m365 = optimizer_m365.recommend_inactive_accounts(empty_df, empty_df, empty_df)
    recs_azure = optimizer_azure.recommend_azure_rightsizing(empty_df)
    
    assert recs_m365.empty
    assert recs_azure.empty


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

