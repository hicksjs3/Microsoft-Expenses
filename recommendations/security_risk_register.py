"""
Security and compliance risk register.
Checks MFA enforcement, feature loss on downgrade, data residency compliance.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
import pandas as pd
from loguru import logger

from infra.config_loader import load_config


class SecurityRiskRegister:
    """Generates security and compliance risk register."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        self.config = load_config(config_path)
        self.mfa_enforcement_date = self.config.get('mfa_enforcement_date', '')
        self.canadian_storage_only = self.config.get('canadian_storage_only', True)
        
    def check_mfa_enforcement(self) -> pd.DataFrame:
        """Check MFA enforcement status for Azure management."""
        risks = []
        
        if not self.mfa_enforcement_date:
            logger.warning("MFA enforcement date not configured")
            return pd.DataFrame()
        
        try:
            enforcement_date = datetime.strptime(self.mfa_enforcement_date, '%Y-%m-%d').date()
            today = datetime.now().date()
            days_until_enforcement = (enforcement_date - today).days
            
            if days_until_enforcement > 0:
                risks.append({
                    'RiskId': 'MFA_ENFORCEMENT_PENDING',
                    'Category': 'Security',
                    'Severity': 'High',
                    'Title': 'MFA Enforcement for Azure Management',
                    'Description': f'MFA will be enforced for Azure resource management on {self.mfa_enforcement_date}',
                    'DaysUntilDeadline': days_until_enforcement,
                    'Status': 'Pending',
                    'Mitigation': 'Enable MFA for all Azure administrators before enforcement date. Test MFA setup in non-prod environment.',
                    'Owner': 'IT Security',
                    'DueDate': self.mfa_enforcement_date,
                    'SnapshotDate': today
                })
            else:
                risks.append({
                    'RiskId': 'MFA_ENFORCEMENT_OVERDUE',
                    'Category': 'Security',
                    'Severity': 'Critical',
                    'Title': 'MFA Enforcement Overdue',
                    'Description': f'MFA enforcement date ({self.mfa_enforcement_date}) has passed',
                    'DaysUntilDeadline': days_until_enforcement,
                    'Status': 'Overdue',
                    'Mitigation': 'Immediately enable MFA for all Azure administrators. Audit current MFA status.',
                    'Owner': 'IT Security',
                    'DueDate': self.mfa_enforcement_date,
                    'SnapshotDate': today
                })
        except ValueError:
            logger.error(f"Invalid MFA enforcement date format: {self.mfa_enforcement_date}")
        
        return pd.DataFrame(risks)
    
    def check_downgrade_risks(self, m365_recommendations_df: pd.DataFrame) -> pd.DataFrame:
        """Validate downgrade recommendations don't remove required security features."""
        risks = []
        
        if m365_recommendations_df.empty:
            return pd.DataFrame()
        
        # Security features that should not be removed
        security_features = {
            'E5': ['Advanced Threat Protection', 'Information Protection', 'Defender'],
            'E3': ['Basic Threat Protection'],
            'Defender': ['Defender for Office 365']
        }
        
        # Check E5 downgrades
        e5_downgrades = m365_recommendations_df[
            (m365_recommendations_df['CurrentSKU'].str.contains('E5', case=False, na=False)) &
            (m365_recommendations_df['ProposedSKU'].str.contains('E3', case=False, na=False))
        ]
        
        for _, rec in e5_downgrades.iterrows():
            user = rec.get('UserPrincipalName', '')
            
            risks.append({
                'RiskId': f'DOWNGRADE_SECURITY_{user}',
                'Category': 'Compliance',
                'Severity': 'Medium',
                'Title': f'Security Feature Loss on E5 Downgrade - {user}',
                'Description': f'Downgrading {user} from E5 to E3 may remove Advanced Threat Protection and Information Protection features',
                'DaysUntilDeadline': None,
                'Status': 'Review Required',
                'Mitigation': 'Verify user does not require E5 security features. Consider E3 + security add-ons if needed.',
                'Owner': 'IT Security',
                'DueDate': None,
                'SnapshotDate': datetime.now().date()
            })
        
        return pd.DataFrame(risks)
    
    def check_data_residency(self, azure_df: pd.DataFrame) -> pd.DataFrame:
        """Flag data residency compliance issues."""
        risks = []
        
        if not self.canadian_storage_only:
            return pd.DataFrame()
        
        if azure_df.empty:
            return pd.DataFrame()
        
        # Check for non-Canadian regions
        canadian_regions = self.config.get('canadian_regions', ['canadacentral', 'canadaeast'])
        
        # Get unique resource locations
        if 'ResourceLocation' in azure_df.columns:
            locations = azure_df['ResourceLocation'].unique()
            
            non_canadian_resources = []
            for location in locations:
                if location and isinstance(location, str):
                    location_lower = location.lower()
                    is_canadian = any(region.lower() in location_lower for region in canadian_regions)
                    
                    if not is_canadian:
                        # Check if it's a known non-Canadian region
                        non_canadian_keywords = ['us', 'eastus', 'westus', 'europe', 'asia', 'uk']
                        if any(keyword in location_lower for keyword in non_canadian_keywords):
                            non_canadian_resources.append(location)
            
            if non_canadian_resources:
                risks.append({
                    'RiskId': 'DATA_RESIDENCY_NON_CANADIAN',
                    'Category': 'Compliance',
                    'Severity': 'High',
                    'Title': 'Non-Canadian Data Residency',
                    'Description': f'Resources found in non-Canadian regions: {", ".join(set(non_canadian_resources))}',
                    'DaysUntilDeadline': None,
                    'Status': 'Active',
                    'Mitigation': 'Review resource locations. Migrate resources to Canadian regions (Canada Central/East) if required by compliance.',
                    'Owner': 'IT Compliance',
                    'DueDate': None,
                    'SnapshotDate': datetime.now().date()
                })
        
        return pd.DataFrame(risks)
    
    def check_untagged_resources(self, azure_df: pd.DataFrame) -> pd.DataFrame:
        """Flag untagged Azure resources."""
        risks = []
        
        if azure_df.empty:
            return pd.DataFrame()
        
        # Check for resources without tags
        if 'Tags' in azure_df.columns:
            untagged_resources = azure_df[
                (azure_df['Tags'].isna()) | 
                (azure_df['Tags'] == '') |
                (azure_df['Tags'] == '{}')
            ]
            
            if not untagged_resources.empty:
                unique_resources = untagged_resources['ResourceId'].nunique()
                untagged_cost = untagged_resources['PreTaxCost'].sum() * 30  # Monthly estimate
                
                if unique_resources > 0:
                    risks.append({
                        'RiskId': 'UNTAGGED_RESOURCES',
                        'Category': 'Governance',
                        'Severity': 'Medium',
                        'Title': 'Untagged Azure Resources',
                        'Description': f'{unique_resources} resources without tags. Estimated monthly cost: ${untagged_cost:.2f}',
                        'DaysUntilDeadline': None,
                        'Status': 'Active',
                        'Mitigation': 'Implement Azure Policy to require tags (app, owner, environment). Tag existing resources.',
                        'Owner': 'Cloud Governance',
                        'DueDate': None,
                        'SnapshotDate': datetime.now().date()
                    })
        
        return pd.DataFrame(risks)
    
    def generate_all_risks(self, data_dir: str, 
                          m365_recommendations_path: Optional[str] = None,
                          output_path: Optional[str] = None) -> pd.DataFrame:
        """Generate complete security risk register."""
        data_path = Path(data_dir)
        
        all_risks = []
        
        # MFA enforcement
        mfa_risks = self.check_mfa_enforcement()
        if not mfa_risks.empty:
            all_risks.append(mfa_risks)
        
        # Downgrade risks
        if m365_recommendations_path and Path(m365_recommendations_path).exists():
            m365_recs = pd.read_excel(m365_recommendations_path)
            downgrade_risks = self.check_downgrade_risks(m365_recs)
            if not downgrade_risks.empty:
                all_risks.append(downgrade_risks)
        
        # Data residency
        azure_df = pd.read_excel(data_path / 'AzureUsage.xlsx') if (data_path / 'AzureUsage.xlsx').exists() else pd.DataFrame()
        if not azure_df.empty:
            residency_risks = self.check_data_residency(azure_df)
            if not residency_risks.empty:
                all_risks.append(residency_risks)
            
            # Untagged resources
            tagging_risks = self.check_untagged_resources(azure_df)
            if not tagging_risks.empty:
                all_risks.append(tagging_risks)
        
        # Combine all risks
        if all_risks:
            combined_df = pd.concat(all_risks, ignore_index=True)
            
            if output_path:
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                combined_df.to_excel(output_path, index=False, sheet_name='SecurityRisks')
                logger.info(f"Saved {len(combined_df)} security risks to {output_path}")
            
            return combined_df
        else:
            logger.info("No security risks identified")
            return pd.DataFrame()


def main():
    """Main entry point."""
    register = SecurityRiskRegister()
    df = register.generate_all_risks('./data', './output/M365_Recommendations.xlsx', './output/Security_Risks.xlsx')
    print(f"Generated {len(df)} security risks")
    if len(df) > 0:
        print(df.head())


if __name__ == "__main__":
    main()

