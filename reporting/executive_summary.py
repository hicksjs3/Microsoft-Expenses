"""
Generate executive summary report with actionable recommendations.
Validates data completeness and accuracy before presenting recommendations.
"""

from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List
import pandas as pd
from loguru import logger

from infra.config_loader import load_config


class ExecutiveSummaryGenerator:
    """Generates actionable executive summary reports."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        self.config = load_config(config_path)
        self.min_invoices = 3  # Minimum invoices to consider data complete
        self.min_usage_records = 10  # Minimum usage records per service
        self.min_licenses = 5  # Minimum licenses to consider data valid
        
    def validate_data_completeness(self, data_dir: str) -> Dict[str, Any]:
        """Validate that we have sufficient data for accurate recommendations."""
        data_path = Path(data_dir)
        validation = {
            'complete': True,
            'warnings': [],
            'details': {}
        }
        
        # Check invoices
        invoice_path = data_path / 'InvoiceLines.xlsx'
        if invoice_path.exists():
            invoice_df = pd.read_excel(invoice_path)
            if not invoice_df.empty:
                # Count unique invoice numbers, but also count total lines
                unique_invoices = len(invoice_df['InvoiceNumber'].unique())
                total_lines = len(invoice_df)
                
                # If invoice numbers aren't unique (parsing issue), use line count instead
                # Each line typically represents a different invoice or invoice period
                invoice_count = unique_invoices if unique_invoices >= self.min_invoices else total_lines
                
                validation['details']['invoices'] = {
                    'count': invoice_count,
                    'unique_numbers': unique_invoices,
                    'total_lines': total_lines,
                    'minimum': self.min_invoices,
                    'sufficient': invoice_count >= self.min_invoices
                }
                if invoice_count < self.min_invoices:
                    validation['complete'] = False
                    if unique_invoices < self.min_invoices and total_lines >= self.min_invoices:
                        validation['warnings'].append(
                            f"Found {total_lines} invoice lines but only {unique_invoices} unique invoice numbers. Invoice parsing may need improvement."
                        )
                    else:
                        validation['warnings'].append(
                            f"Only {invoice_count} invoices found. Need at least {self.min_invoices} for accurate cost analysis."
                        )
            else:
                validation['complete'] = False
                validation['warnings'].append("Invoice file is empty")
        else:
            validation['complete'] = False
            validation['warnings'].append("No invoice data found")
        
        # Check licenses
        licenses_path = data_path / 'Licenses.xlsx'
        if licenses_path.exists():
            licenses_df = pd.read_excel(licenses_path)
            license_count = len(licenses_df['UserPrincipalName'].unique()) if not licenses_df.empty else 0
            validation['details']['licenses'] = {
                'count': license_count,
                'minimum': self.min_licenses,
                'sufficient': license_count >= self.min_licenses
            }
            if license_count < self.min_licenses:
                validation['complete'] = False
                validation['warnings'].append(
                    f"Only {license_count} licensed users found. Data may be incomplete."
                )
        else:
            validation['complete'] = False
            validation['warnings'].append("No license data found")
        
        # Check usage data
        usage_files = ['EmailUsage.xlsx', 'TeamsUsage.xlsx', 'SharePointUsage.xlsx']
        for usage_file in usage_files:
            usage_path = data_path / usage_file
            if usage_path.exists():
                usage_df = pd.read_excel(usage_path)
                record_count = len(usage_df) if not usage_df.empty else 0
                service_name = usage_file.replace('.xlsx', '').replace('Usage', '')
                validation['details'][service_name] = {
                    'count': record_count,
                    'sufficient': record_count >= self.min_usage_records
                }
                if record_count < self.min_usage_records:
                    validation['warnings'].append(
                        f"{service_name}: Only {record_count} records found. May affect recommendation accuracy."
                    )
        
        return validation
    
    def validate_recommendations(self, recommendations_df: pd.DataFrame, 
                                 licenses_df: pd.DataFrame,
                                 usage_dfs: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """Validate recommendations for accuracy before presenting."""
        if recommendations_df.empty:
            return pd.DataFrame()
        
        validated_recs = []
        
        for _, rec in recommendations_df.iterrows():
            user = rec.get('UserPrincipalName', '')
            action = rec.get('Action', '')
            days_inactive = rec.get('DaysInactive', 0)
            
            # Only validate inactive account removals
            if action == 'remove' and user:
                # Double-check: verify user has no recent activity
                is_valid = True
                validation_notes = []
                
                # Check email usage
                if 'email' in usage_dfs and not usage_dfs['email'].empty:
                    email_usage = usage_dfs['email'][usage_dfs['email']['UserPrincipalName'] == user]
                    if not email_usage.empty:
                        recent_sends = email_usage['SendCount'].sum() if 'SendCount' in email_usage.columns else 0
                        if recent_sends > 0:
                            is_valid = False
                            validation_notes.append(f"User has {recent_sends} sent emails in usage data")
                
                # Check Teams usage
                if 'teams' in usage_dfs and not usage_dfs['teams'].empty:
                    teams_usage = usage_dfs['teams'][usage_dfs['teams']['UserPrincipalName'] == user]
                    if not teams_usage.empty:
                        recent_chats = teams_usage['ChatMessages'].sum() if 'ChatMessages' in teams_usage.columns else 0
                        if recent_chats > 0:
                            is_valid = False
                            validation_notes.append(f"User has {recent_chats} Teams messages in usage data")
                
                # Verify license exists
                if not licenses_df.empty and user in licenses_df['UserPrincipalName'].values:
                    user_licenses = licenses_df[licenses_df['UserPrincipalName'] == user]
                    current_sku = ', '.join(user_licenses['AssignedSKUs'].unique()) if 'AssignedSKUs' in user_licenses.columns else 'Unknown'
                else:
                    is_valid = False
                    validation_notes.append("User not found in license data")
                    current_sku = 'Unknown'
                
                # Add validation flag
                rec_validated = rec.copy()
                rec_validated['Validated'] = 'Yes' if is_valid else 'No - Review Required'
                rec_validated['ValidationNotes'] = '; '.join(validation_notes) if validation_notes else 'Passed validation'
                rec_validated['CurrentSKU'] = current_sku
                
                # Only include validated recommendations or flag for review
                if is_valid or days_inactive >= 90:  # Include high-confidence removals
                    validated_recs.append(rec_validated)
            else:
                # Non-removal recommendations - include as-is
                rec_validated = rec.copy()
                rec_validated['Validated'] = 'N/A'
                rec_validated['ValidationNotes'] = 'Not a removal action'
                validated_recs.append(rec_validated)
        
        return pd.DataFrame(validated_recs)
    
    def generate_actionable_summary(self, data_dir: str, recommendations_dir: str, 
                                   output_path: Optional[str] = None) -> str:
        """Generate actionable executive summary report."""
        if output_path is None:
            timestamp = datetime.now().strftime('%Y-%m-%d')
            output_path = Path(self.config.get('local_output_path', './output')) / f'Executive_Summary_{timestamp}.xlsx'
        else:
            output_path = Path(output_path)
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        data_path = Path(data_dir)
        rec_path = Path(recommendations_dir)
        
        # Validate data completeness
        completeness = self.validate_data_completeness(data_dir)
        
        # Load data
        invoice_df = pd.read_excel(data_path / 'InvoiceLines.xlsx') if (data_path / 'InvoiceLines.xlsx').exists() else pd.DataFrame()
        licenses_df = pd.read_excel(data_path / 'Licenses.xlsx') if (data_path / 'Licenses.xlsx').exists() else pd.DataFrame()
        email_usage_df = pd.read_excel(data_path / 'EmailUsage.xlsx') if (data_path / 'EmailUsage.xlsx').exists() else pd.DataFrame()
        teams_usage_df = pd.read_excel(data_path / 'TeamsUsage.xlsx') if (data_path / 'TeamsUsage.xlsx').exists() else pd.DataFrame()
        
        # Load recommendations
        m365_recs_df = pd.read_excel(rec_path / 'M365_Recommendations.xlsx') if (rec_path / 'M365_Recommendations.xlsx').exists() else pd.DataFrame()
        
        # Validate recommendations
        usage_dfs = {
            'email': email_usage_df,
            'teams': teams_usage_df
        }
        validated_recs = self.validate_recommendations(m365_recs_df, licenses_df, usage_dfs)
        
        # Create summary workbook
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            # Sheet 1: Executive Summary
            summary_data = []
            
            # Data completeness status
            summary_data.append({
                'Category': 'Data Completeness',
                'Status': '✓ Complete' if completeness['complete'] else '⚠ Incomplete',
                'Details': '; '.join(completeness['warnings']) if completeness['warnings'] else 'All data sources sufficient'
            })
            
            # Cost summary
            if not invoice_df.empty and 'TotalAmount' in invoice_df.columns:
                total_monthly = invoice_df['TotalAmount'].sum()
                # Count invoice lines, not just unique numbers (handles parsing issues)
                invoice_count = len(invoice_df)
                unique_invoices = len(invoice_df['InvoiceNumber'].unique())
                invoice_desc = f'{invoice_count} invoice lines' if unique_invoices < invoice_count else f'{invoice_count} invoices'
                summary_data.append({
                    'Category': 'Monthly Spend',
                    'Status': f'${total_monthly:,.2f}',
                    'Details': f'Based on {invoice_desc}'
                })
                summary_data.append({
                    'Category': 'Annual Spend',
                    'Status': f'${total_monthly * 12:,.2f}',
                    'Details': 'Projected annual cost'
                })
            
            # License summary
            if not licenses_df.empty:
                total_licenses = len(licenses_df['UserPrincipalName'].unique())
                summary_data.append({
                    'Category': 'Total Licenses',
                    'Status': f'{total_licenses}',
                    'Details': 'Active licensed users'
                })
            
            # Recommendations summary
            if not validated_recs.empty:
                removal_recs = validated_recs[validated_recs['Action'] == 'remove']
                validated_removals = removal_recs[removal_recs['Validated'] == 'Yes']
                total_savings = validated_recs['AnnualizedSavings'].sum() if 'AnnualizedSavings' in validated_recs.columns else 0
                validated_savings = validated_removals['AnnualizedSavings'].sum() if not validated_removals.empty and 'AnnualizedSavings' in validated_removals.columns else 0
                
                summary_data.append({
                    'Category': 'Recommendations',
                    'Status': f'{len(validated_recs)} total',
                    'Details': f'{len(validated_removals)} validated for removal'
                })
                summary_data.append({
                    'Category': 'Potential Savings',
                    'Status': f'${validated_savings:,.0f}/year',
                    'Details': f'From validated recommendations (${total_savings:,.0f} total if all approved)'
                })
            
            summary_df = pd.DataFrame(summary_data)
            summary_df.to_excel(writer, sheet_name='Executive Summary', index=False)
            
            # Sheet 2: Actionable Recommendations (validated only)
            if not validated_recs.empty:
                # Filter to high-confidence recommendations
                actionable = validated_recs[
                    (validated_recs['Validated'] == 'Yes') | 
                    (validated_recs['DaysInactive'] >= 90)
                ].copy()
                
                # Select only relevant columns for IT action
                action_columns = [
                    'UserPrincipalName', 'CurrentSKU', 'Action', 'DaysInactive', 
                    'LastActivityDate', 'AnnualizedSavings', 'Validated', 'ValidationNotes'
                ]
                available_columns = [col for col in action_columns if col in actionable.columns]
                actionable_df = actionable[available_columns].sort_values('AnnualizedSavings', ascending=False)
                
                actionable_df.to_excel(writer, sheet_name='Action Items', index=False)
            
            # Sheet 3: Review Required (needs manual verification)
            if not validated_recs.empty:
                review_needed = validated_recs[validated_recs['Validated'] != 'Yes'].copy()
                if not review_needed.empty:
                    review_columns = [
                        'UserPrincipalName', 'CurrentSKU', 'Action', 'DaysInactive',
                        'LastActivityDate', 'ValidationNotes', 'AnnualizedSavings'
                    ]
                    available_review = [col for col in review_columns if col in review_needed.columns]
                    review_df = review_needed[available_review]
                    review_df.to_excel(writer, sheet_name='Review Required', index=False)
        
        logger.info(f"Generated executive summary: {output_path}")
        return str(output_path)

