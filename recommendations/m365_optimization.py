"""
M365 license optimization recommendations.
Identifies inactive accounts, E5 downgrade opportunities, and add-on audits.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional
import pandas as pd
from loguru import logger

from infra.config_loader import load_config


class M365Optimizer:
    """Generates M365 license optimization recommendations."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        self.config = load_config(config_path)
        self.inactive_thresholds = self.config.get('inactive_user_threshold_days', [30, 60, 90])
        self.e5_analysis_days = self.config.get('e5_downgrade_analysis_days', 60)
        
        # E5-only features that should be checked
        self.e5_features = [
            'Defender',
            'Purview',
            'AudioConferencing',
            'AdvancedThreatProtection',
            'InformationProtection'
        ]
        
    def _calculate_actual_license_cost(self, data_dir: str, total_licenses: int = None) -> float:
        """Calculate actual cost per license per year from invoice data."""
        try:
            invoice_path = Path(data_dir) / 'InvoiceLines.xlsx'
            licenses_path = Path(data_dir) / 'Licenses.xlsx'
            
            if invoice_path.exists():
                invoice_df = pd.read_excel(invoice_path)
                if not invoice_df.empty and 'TotalAmount' in invoice_df.columns:
                    total_monthly_cost = invoice_df['TotalAmount'].sum()
                    
                    # Try to get license count from invoice
                    if 'Quantity' in invoice_df.columns:
                        invoice_license_count = invoice_df['Quantity'].sum()
                    else:
                        invoice_license_count = 0
                    
                    # Use total licenses from licenses file if invoice is incomplete
                    if invoice_license_count < 10 and licenses_path.exists() and total_licenses:
                        # Invoice data looks incomplete, use licenses file count
                        logger.info(f"Invoice shows only {invoice_license_count} licenses, but {total_licenses} total licenses found")
                        logger.info(f"Using total licenses count for cost calculation")
                        if total_licenses > 0:
                            monthly_cost_per_license = total_monthly_cost / total_licenses
                            annual_cost_per_license = monthly_cost_per_license * 12
                            logger.info(f"Calculated actual license cost: ${annual_cost_per_license:.2f}/year (${monthly_cost_per_license:.2f}/month)")
                            return annual_cost_per_license
                    elif invoice_license_count > 0:
                        # Use invoice data if it looks complete
                        monthly_cost_per_license = total_monthly_cost / invoice_license_count
                        annual_cost_per_license = monthly_cost_per_license * 12
                        logger.info(f"Calculated actual license cost: ${annual_cost_per_license:.2f}/year from invoice data")
                        return annual_cost_per_license
            
            # Fallback: Conservative estimate
            logger.warning("Could not calculate from invoice data, using conservative estimate")
            return 200.0  # Conservative estimate: ~$17/month = $200/year
        except Exception as e:
            logger.warning(f"Could not calculate license cost: {e}, using estimate")
            return 200.0
    
    def recommend_inactive_accounts(self, licenses_df: pd.DataFrame, 
                                   email_usage_df: pd.DataFrame,
                                   teams_usage_df: pd.DataFrame,
                                   data_dir: str = None) -> pd.DataFrame:
        """Identify inactive accounts for removal or conversion to shared mailbox."""
        recommendations = []
        
        if licenses_df.empty:
            return pd.DataFrame()
        
        # Calculate actual license cost
        total_licensed_users = len(licenses_df['UserPrincipalName'].unique())
        if data_dir:
            annual_cost_per_license = self._calculate_actual_license_cost(data_dir, total_licensed_users)
        else:
            annual_cost_per_license = 200.0  # Fallback estimate
        
        # Get all licensed users
        licensed_users = set(licenses_df['UserPrincipalName'].unique())
        
        # Calculate last activity date for each user
        user_activity = {}
        
        # Check email activity
        if not email_usage_df.empty and 'UserPrincipalName' in email_usage_df.columns:
            for _, row in email_usage_df.iterrows():
                user = row['UserPrincipalName']
                send_count = row.get('SendCount', 0)
                read_count = row.get('ReadCount', 0)
                received_count = row.get('ReceivedCount', 0)
                
                if send_count > 0 or read_count > 0 or received_count > 0:
                    snapshot_date = row.get('SnapshotDate', datetime.now().date())
                    if user not in user_activity or snapshot_date > user_activity[user]:
                        user_activity[user] = snapshot_date
        
        # Check Teams activity
        if not teams_usage_df.empty and 'UserPrincipalName' in teams_usage_df.columns:
            for _, row in teams_usage_df.iterrows():
                user = row['UserPrincipalName']
                chat_messages = row.get('ChatMessages', 0)
                meetings = row.get('MeetingsOrganized', 0)
                calls = row.get('Calls', 0)
                
                if chat_messages > 0 or meetings > 0 or calls > 0:
                    snapshot_date = row.get('SnapshotDate', datetime.now().date())
                    if user not in user_activity or snapshot_date > user_activity[user]:
                        user_activity[user] = snapshot_date
        
        # Generate recommendations for inactive users
        today = datetime.now().date()
        
        for user in licensed_users:
            last_activity = user_activity.get(user)
            
            if last_activity:
                days_inactive = (today - last_activity).days
            else:
                # No activity found - assume inactive for max threshold
                days_inactive = max(self.inactive_thresholds)
            
            # Get user's current SKU
            user_licenses = licenses_df[licenses_df['UserPrincipalName'] == user]
            current_skus = user_licenses['AssignedSKUs'].unique().tolist()
            current_sku = ', '.join(current_skus) if current_skus else 'Unknown'
            
            # Determine recommendation based on inactivity period
            if days_inactive >= 90:
                action = 'remove'
                savings_estimate = annual_cost_per_license  # Use actual cost
            elif days_inactive >= 60:
                action = 'convert_to_shared_mailbox'
                savings_estimate = annual_cost_per_license * 0.9  # Shared mailbox saves ~90%
            elif days_inactive >= 30:
                action = 'review'
                savings_estimate = 0
            else:
                continue  # Active user, skip
            
            recommendations.append({
                'UserPrincipalName': user,
                'CurrentSKU': current_sku,
                'ProposedSKU': 'None' if action == 'remove' else 'Shared Mailbox',
                'DaysInactive': days_inactive,
                'LastActivityDate': last_activity if last_activity else 'Never',
                'Action': action,
                'AnnualizedSavings': savings_estimate,
                'Risk': 'Low' if action == 'remove' and days_inactive >= 90 else 'Medium',
                'Mitigation': f'Pilot with {action} for users inactive {days_inactive}+ days. Verify no critical data before removal.',
                'SnapshotDate': today
            })
        
        return pd.DataFrame(recommendations)
    
    def recommend_m365_downgrades(self, licenses_df: pd.DataFrame,
                                 email_usage_df: pd.DataFrame,
                                 teams_usage_df: pd.DataFrame) -> pd.DataFrame:
        """Flag E5 users with low/no usage of E5-only features for downgrade."""
        recommendations = []
        
        if licenses_df.empty:
            return pd.DataFrame()
        
        # Find E5 users
        e5_users = licenses_df[
            licenses_df['AssignedSKUs'].str.contains('E5', case=False, na=False)
        ]['UserPrincipalName'].unique()
        
        if len(e5_users) == 0:
            logger.info("No E5 users found")
            return pd.DataFrame()
        
        # Analyze usage for E5 users
        today = datetime.now().date()
        analysis_start = today - timedelta(days=self.e5_analysis_days)
        
        for user in e5_users:
            # Check if user has activity in the analysis period
            user_email_usage = email_usage_df[
                (email_usage_df['UserPrincipalName'] == user) &
                (pd.to_datetime(email_usage_df['SnapshotDate']) >= analysis_start)
            ] if not email_usage_df.empty else pd.DataFrame()
            
            user_teams_usage = teams_usage_df[
                (teams_usage_df['UserPrincipalName'] == user) &
                (pd.to_datetime(teams_usage_df['SnapshotDate']) >= analysis_start)
            ] if not teams_usage_df.empty else pd.DataFrame()
            
            # Calculate activity metrics
            total_email_sends = user_email_usage['SendCount'].sum() if not user_email_usage.empty else 0
            total_teams_messages = user_teams_usage['ChatMessages'].sum() if not user_teams_usage.empty else 0
            
            # Check for E5 feature usage (simplified - would need actual feature usage data)
            # For now, assume low activity = low E5 feature usage
            e5_feature_usage = False  # Would check Defender, Purview, etc. if data available
            
            # Recommend downgrade if low activity and no E5 feature usage
            if total_email_sends < 10 and total_teams_messages < 10 and not e5_feature_usage:
                user_licenses = licenses_df[licenses_df['UserPrincipalName'] == user]
                current_sku = ', '.join(user_licenses['AssignedSKUs'].unique())
                
                # Estimate savings (E5 ~$57/user/month, E3 ~$36/user/month)
                monthly_savings = 21  # Approximate difference
                annual_savings = monthly_savings * 12
                
                recommendations.append({
                    'UserPrincipalName': user,
                    'CurrentSKU': current_sku,
                    'ProposedSKU': 'E3',
                    'AnnualizedSavings': annual_savings,
                    'Risk': 'Medium',
                    'Mitigation': 'Pilot downgrade with 5 users. Verify no E5-only features needed (Defender, Purview, Audio Conferencing). Rollback plan: re-assign E5 within 24 hours if issues.',
                    'FeatureGap': 'May lose: Advanced Threat Protection, Information Protection, Audio Conferencing',
                    'SnapshotDate': today
                })
        
        return pd.DataFrame(recommendations)
    
    def recommend_addon_audit(self, licenses_df: pd.DataFrame,
                             usage_dfs: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """Review Visio/Project/Power BI Pro/Fabric authors vs viewers."""
        recommendations = []
        
        if licenses_df.empty:
            return pd.DataFrame()
        
        # Add-on SKUs to audit
        addon_skus = {
            'VISIOCLIENT': 'Visio',
            'PROJECTPROFESSIONAL': 'Project',
            'POWER_BI_PRO': 'Power BI Pro',
            'FABRIC': 'Fabric'
        }
        
        for sku_code, addon_name in addon_skus.items():
            addon_users = licenses_df[
                licenses_df['AssignedSKUs'].str.contains(sku_code, case=False, na=False)
            ]['UserPrincipalName'].unique()
            
            if len(addon_users) > 0:
                # Check usage (simplified - would need actual add-on usage data)
                # For now, flag for manual review
                for user in addon_users:
                    recommendations.append({
                        'UserPrincipalName': user,
                        'CurrentSKU': addon_name,
                        'ProposedSKU': 'Review Required',
                        'AnnualizedSavings': 0,  # Requires manual assessment
                        'Risk': 'Low',
                        'Mitigation': f'Review {addon_name} usage for user. Consider viewer license or removal if unused.',
                        'SnapshotDate': datetime.now().date()
                    })
        
        return pd.DataFrame(recommendations)
    
    def generate_all_recommendations(self, data_dir: str, output_path: Optional[str] = None) -> pd.DataFrame:
        """Generate all M365 optimization recommendations."""
        data_path = Path(data_dir)
        
        # Load data
        licenses_df = pd.read_excel(data_path / 'Licenses.xlsx') if (data_path / 'Licenses.xlsx').exists() else pd.DataFrame()
        email_usage_df = pd.read_excel(data_path / 'EmailUsage.xlsx') if (data_path / 'EmailUsage.xlsx').exists() else pd.DataFrame()
        teams_usage_df = pd.read_excel(data_path / 'TeamsUsage.xlsx') if (data_path / 'TeamsUsage.xlsx').exists() else pd.DataFrame()
        
        # Generate recommendations
        all_recommendations = []
        
        # Inactive accounts (pass data_dir for cost calculation)
        inactive_recs = self.recommend_inactive_accounts(licenses_df, email_usage_df, teams_usage_df, data_dir)
        if not inactive_recs.empty:
            inactive_recs['RecommendationType'] = 'Inactive Account'
            all_recommendations.append(inactive_recs)
        
        # E5 downgrades
        downgrade_recs = self.recommend_m365_downgrades(licenses_df, email_usage_df, teams_usage_df)
        if not downgrade_recs.empty:
            downgrade_recs['RecommendationType'] = 'E5 Downgrade'
            all_recommendations.append(downgrade_recs)
        
        # Add-on audit
        usage_dfs = {
            'email': email_usage_df,
            'teams': teams_usage_df
        }
        addon_recs = self.recommend_addon_audit(licenses_df, usage_dfs)
        if not addon_recs.empty:
            addon_recs['RecommendationType'] = 'Add-on Audit'
            all_recommendations.append(addon_recs)
        
        # Combine all recommendations
        if all_recommendations:
            combined_df = pd.concat(all_recommendations, ignore_index=True)
            
            if output_path:
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                combined_df.to_excel(output_path, index=False, sheet_name='M365Recommendations')
                logger.info(f"Saved {len(combined_df)} M365 recommendations to {output_path}")
            
            return combined_df
        else:
            logger.info("No M365 recommendations generated")
            return pd.DataFrame()


def main():
    """Main entry point."""
    optimizer = M365Optimizer()
    df = optimizer.generate_all_recommendations('./data', './output/M365_Recommendations.xlsx')
    print(f"Generated {len(df)} recommendations")
    if len(df) > 0:
        print(df.head())


if __name__ == "__main__":
    main()

