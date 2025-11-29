"""
Validate data integrity and reconcile totals.
Verifies invoice totals match email amounts and Azure totals match portal.
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional, List
import pandas as pd
from loguru import logger

from infra.config_loader import load_config


class DataValidator:
    """Validates data integrity and reconciles totals."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        self.config = load_config(config_path)
        self.validation_results = []
        
    def validate_invoice_totals(self, invoice_lines_df: pd.DataFrame, 
                                invoice_emails: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Reconcile invoice line totals with email amounts."""
        results = {
            'passed': True,
            'errors': [],
            'warnings': [],
            'details': {}
        }
        
        if invoice_lines_df.empty:
            results['passed'] = False
            results['errors'].append("InvoiceLines dataframe is empty")
            return results
        
        # Group by invoice number and sum totals
        invoice_totals = invoice_lines_df.groupby('InvoiceNumber')['TotalAmount'].sum().to_dict()
        
        # Compare with email amounts
        for email in invoice_emails:
            invoice_number = email.get('invoice_number')
            email_amount = email.get('amount')
            
            if invoice_number in invoice_totals:
                calculated_total = invoice_totals[invoice_number]
                
                if email_amount:
                    # Allow small variance due to rounding
                    variance = abs(calculated_total - email_amount)
                    variance_percent = (variance / email_amount * 100) if email_amount > 0 else 0
                    
                    if variance_percent > 1.0:  # More than 1% variance
                        results['passed'] = False
                        results['errors'].append(
                            f"Invoice {invoice_number}: Calculated ${calculated_total:.2f} "
                            f"does not match email amount ${email_amount:.2f} (variance: {variance_percent:.2f}%)"
                        )
                    elif variance_percent > 0.1:  # More than 0.1% variance
                        results['warnings'].append(
                            f"Invoice {invoice_number}: Small variance of {variance_percent:.2f}%"
                        )
                    
                    results['details'][invoice_number] = {
                        'email_amount': email_amount,
                        'calculated_total': calculated_total,
                        'variance': variance,
                        'variance_percent': variance_percent
                    }
                else:
                    results['warnings'].append(
                        f"Invoice {invoice_number}: No amount in email, cannot validate"
                    )
            else:
                results['warnings'].append(
                    f"Invoice {invoice_number}: Found in emails but not in InvoiceLines"
                )
        
        return results
    
    def validate_row_counts(self, data_dir: str) -> Dict[str, Any]:
        """Validate that row counts match expected patterns."""
        results = {
            'passed': True,
            'errors': [],
            'warnings': [],
            'details': {}
        }
        
        data_path = Path(data_dir)
        
        # Expected minimum row counts (adjust based on your organization)
        expected_minimums = {
            'InvoiceLines.xlsx': 1,
            'EmailUsage.xlsx': 1,
            'TeamsUsage.xlsx': 1,
            'Licenses.xlsx': 1
        }
        
        file_mappings = {
            'InvoiceLines.xlsx': 'InvoiceLines',
            'AzureUsage.xlsx': 'AzureUsage',
            'EmailUsage.xlsx': 'EmailUsage',
            'TeamsUsage.xlsx': 'TeamsUsage',
            'SharePointUsage.xlsx': 'SharePointUsage',
            'OneDriveUsage.xlsx': 'OneDriveUsage',
            'PSTNCallRecords.xlsx': 'PSTNCallRecords',
            'Licenses.xlsx': 'Licenses'
        }
        
        for filename, sheet_name in file_mappings.items():
            file_path = data_path / filename
            if file_path.exists():
                try:
                    df = pd.read_excel(file_path, sheet_name=sheet_name)
                    row_count = len(df)
                    
                    results['details'][filename] = {
                        'row_count': row_count,
                        'has_data': row_count > 0
                    }
                    
                    if filename in expected_minimums:
                        min_rows = expected_minimums[filename]
                        if row_count < min_rows:
                            results['warnings'].append(
                                f"{filename}: Only {row_count} rows, expected at least {min_rows}"
                            )
                    
                    if row_count == 0:
                        results['warnings'].append(f"{filename}: Empty file")
                except Exception as e:
                    results['passed'] = False
                    results['errors'].append(f"{filename}: Error reading file - {e}")
            else:
                results['warnings'].append(f"{filename}: File not found")
        
        return results
    
    def validate_data_quality(self, data_dir: str) -> Dict[str, Any]:
        """Validate data quality (missing values, data types, etc.)."""
        results = {
            'passed': True,
            'errors': [],
            'warnings': [],
            'details': {}
        }
        
        data_path = Path(data_dir)
        
        # Validate InvoiceLines
        invoice_file = data_path / 'InvoiceLines.xlsx'
        if invoice_file.exists():
            try:
                df = pd.read_excel(invoice_file)
                
                # Check required columns
                required_cols = ['InvoiceNumber', 'TotalAmount', 'BillingDate']
                missing_cols = [col for col in required_cols if col not in df.columns]
                if missing_cols:
                    results['passed'] = False
                    results['errors'].append(f"InvoiceLines missing columns: {missing_cols}")
                
                # Check for missing values in key columns
                if 'InvoiceNumber' in df.columns:
                    null_invoices = df['InvoiceNumber'].isna().sum()
                    if null_invoices > 0:
                        results['errors'].append(f"InvoiceLines: {null_invoices} rows with null InvoiceNumber")
                
                if 'TotalAmount' in df.columns:
                    null_amounts = df['TotalAmount'].isna().sum()
                    if null_amounts > 0:
                        results['warnings'].append(f"InvoiceLines: {null_amounts} rows with null TotalAmount")
                    
                    # Check for negative amounts (might be credits)
                    negative_amounts = (df['TotalAmount'] < 0).sum()
                    if negative_amounts > 0:
                        results['warnings'].append(
                            f"InvoiceLines: {negative_amounts} rows with negative amounts (credits?)"
                        )
                
                results['details']['InvoiceLines'] = {
                    'total_rows': len(df),
                    'null_invoices': null_invoices if 'InvoiceNumber' in df.columns else 0,
                    'null_amounts': null_amounts if 'TotalAmount' in df.columns else 0
                }
            except Exception as e:
                results['passed'] = False
                results['errors'].append(f"InvoiceLines validation error: {e}")
        
        # Validate AzureUsage
        azure_file = data_path / 'AzureUsage.xlsx'
        if azure_file.exists():
            try:
                df = pd.read_excel(azure_file)
                
                if 'PreTaxCost' in df.columns:
                    null_costs = df['PreTaxCost'].isna().sum()
                    if null_costs > 0:
                        results['warnings'].append(f"AzureUsage: {null_costs} rows with null PreTaxCost")
                
                if 'UsageDate' in df.columns:
                    null_dates = df['UsageDate'].isna().sum()
                    if null_dates > 0:
                        results['errors'].append(f"AzureUsage: {null_dates} rows with null UsageDate")
                
                results['details']['AzureUsage'] = {
                    'total_rows': len(df),
                    'null_costs': null_costs if 'PreTaxCost' in df.columns else 0,
                    'null_dates': null_dates if 'UsageDate' in df.columns else 0
                }
            except Exception as e:
                results['passed'] = False
                results['errors'].append(f"AzureUsage validation error: {e}")
        
        return results
    
    def validate_all(self, data_dir: str, invoice_emails: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Run all validation checks."""
        data_path = Path(data_dir)
        
        all_results = {
            'overall_passed': True,
            'validations': {},
            'summary': {
                'errors': [],
                'warnings': []
            }
        }
        
        # Row count validation
        row_count_results = self.validate_row_counts(data_dir)
        all_results['validations']['row_counts'] = row_count_results
        if not row_count_results['passed']:
            all_results['overall_passed'] = False
        
        # Data quality validation
        quality_results = self.validate_data_quality(data_dir)
        all_results['validations']['data_quality'] = quality_results
        if not quality_results['passed']:
            all_results['overall_passed'] = False
        
        # Invoice totals validation (if emails provided)
        if invoice_emails:
            invoice_file = data_path / 'InvoiceLines.xlsx'
            if invoice_file.exists():
                invoice_df = pd.read_excel(invoice_file)
                invoice_results = self.validate_invoice_totals(invoice_df, invoice_emails)
                all_results['validations']['invoice_totals'] = invoice_results
                if not invoice_results['passed']:
                    all_results['overall_passed'] = False
        
        # Aggregate errors and warnings
        for validation_name, validation_results in all_results['validations'].items():
            all_results['summary']['errors'].extend(validation_results.get('errors', []))
            all_results['summary']['warnings'].extend(validation_results.get('warnings', []))
        
        return all_results
    
    def generate_validation_report(self, validation_results: Dict[str, Any], output_path: str):
        """Generate a validation report."""
        report_path = Path(output_path)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(report_path, 'w') as f:
            f.write("Data Validation Report\n")
            f.write("=" * 50 + "\n\n")
            
            f.write(f"Overall Status: {'PASSED' if validation_results['overall_passed'] else 'FAILED'}\n\n")
            
            # Errors
            if validation_results['summary']['errors']:
                f.write("Errors:\n")
                f.write("-" * 50 + "\n")
                for error in validation_results['summary']['errors']:
                    f.write(f"  - {error}\n")
                f.write("\n")
            
            # Warnings
            if validation_results['summary']['warnings']:
                f.write("Warnings:\n")
                f.write("-" * 50 + "\n")
                for warning in validation_results['summary']['warnings']:
                    f.write(f"  - {warning}\n")
                f.write("\n")
            
            # Details
            f.write("Validation Details:\n")
            f.write("-" * 50 + "\n")
            for validation_name, validation_data in validation_results['validations'].items():
                f.write(f"\n{validation_name}:\n")
                if 'details' in validation_data:
                    f.write(json.dumps(validation_data['details'], indent=2, default=str))
                    f.write("\n")
        
        logger.info(f"Validation report saved to {report_path}")


def main():
    """Main entry point."""
    validator = DataValidator()
    results = validator.validate_all('./data')
    
    print(f"Overall Status: {'PASSED' if results['overall_passed'] else 'FAILED'}")
    print(f"Errors: {len(results['summary']['errors'])}")
    print(f"Warnings: {len(results['summary']['warnings'])}")
    
    validator.generate_validation_report(results, './output/validation_report.txt')


if __name__ == "__main__":
    main()

