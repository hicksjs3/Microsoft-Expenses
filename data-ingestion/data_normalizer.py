"""
Normalize all data sources to standard schemas.
Maps SKUs to workloads, standardizes dates and currencies, adds metadata tags.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
import pandas as pd
from loguru import logger

from infra.config_loader import load_config


class DataNormalizer:
    """Normalizes data from all sources to standard schemas."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        self.config = load_config(config_path)
        self.workload_map_path = Path(__file__).parent.parent / 'powerbi' / 'workload_map.csv'
        self.workload_map = self._load_workload_map()
        
    def _load_workload_map(self) -> Dict[str, str]:
        """Load SKU to workload mapping."""
        if self.workload_map_path.exists():
            try:
                df = pd.read_csv(self.workload_map_path)
                return dict(zip(df['SKU'], df['Workload']))
            except Exception as e:
                logger.warning(f"Could not load workload map: {e}")
        
        # Default mapping for common SKUs
        return {
            'ENTERPRISEPACK': 'Exchange',
            'ENTERPRISEPREMIUM': 'SharePoint',
            'MCOSTANDARD': 'Teams',
            'MCOPSTN2': 'Teams',
            'MCOPSTN1': 'Teams',
            'VISIOCLIENT': 'Visio',
            'PROJECTPROFESSIONAL': 'Project',
            'POWER_BI_PRO': 'Power BI',
            'MICROSOFT365': 'Microsoft 365',
            'O365_BUSINESS': 'Microsoft 365',
            'E3': 'Microsoft 365',
            'E5': 'Microsoft 365'
        }
    
    def normalize_invoice_lines(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize InvoiceLines dataframe."""
        if df.empty:
            return df
        
        # Ensure all required columns exist
        required_cols = {
            'InvoiceNumber': '',
            'LineId': '',
            'Service': 'Unknown',
            'SKU': 'Unknown',
            'Quantity': 1,
            'UnitPrice': 0.0,
            'NetAmount': 0.0,
            'TaxAmount': 0.0,
            'TotalAmount': 0.0,
            'BillingDate': None,
            'Currency': 'CAD',
            'ServicePeriodStart': None,
            'ServicePeriodEnd': None
        }
        
        for col, default in required_cols.items():
            if col not in df.columns:
                df[col] = default
        
        # Standardize dates
        date_cols = ['BillingDate', 'ServicePeriodStart', 'ServicePeriodEnd']
        for col in date_cols:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors='coerce').dt.date
        
        # Map SKU to workload
        if 'SKU' in df.columns:
            df['Workload'] = df['SKU'].map(self.workload_map).fillna('Unknown')
            # Update Service column if it's Unknown
            df.loc[df['Service'] == 'Unknown', 'Service'] = df.loc[df['Service'] == 'Unknown', 'Workload']
        
        # Standardize currency
        if 'Currency' in df.columns:
            df['Currency'] = df['Currency'].str.upper().fillna('CAD')
        
        # Add month column for grouping
        if 'BillingDate' in df.columns:
            df['Month'] = pd.to_datetime(df['BillingDate']).dt.to_period('M').astype(str)
        
        # Ensure numeric columns
        numeric_cols = ['Quantity', 'UnitPrice', 'NetAmount', 'TaxAmount', 'TotalAmount']
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        
        return df
    
    def normalize_azure_usage(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize AzureUsage dataframe."""
        if df.empty:
            return df
        
        # Ensure all required columns exist
        required_cols = {
            'UsageDate': None,
            'ServiceName': 'Unknown',
            'MeterCategory': 'Unknown',
            'ResourceId': '',
            'ResourceGroup': '',
            'Tags': '',
            'PreTaxCost': 0.0,
            'Currency': 'CAD',
            'SubscriptionId': ''
        }
        
        for col, default in required_cols.items():
            if col not in df.columns:
                df[col] = default
        
        # Standardize dates
        if 'UsageDate' in df.columns:
            df['UsageDate'] = pd.to_datetime(df['UsageDate'], errors='coerce').dt.date
        
        # Add month column
        df['Month'] = pd.to_datetime(df['UsageDate']).dt.to_period('M').astype(str)
        
        # Parse tags JSON if present
        if 'Tags' in df.columns:
            def parse_tags(tag_str):
                if pd.isna(tag_str) or tag_str == '':
                    return {}
                try:
                    if isinstance(tag_str, str):
                        return json.loads(tag_str)
                    return tag_str if isinstance(tag_str, dict) else {}
                except:
                    return {}
            
            df['TagsParsed'] = df['Tags'].apply(parse_tags)
        
        # Ensure numeric columns
        if 'PreTaxCost' in df.columns:
            df['PreTaxCost'] = pd.to_numeric(df['PreTaxCost'], errors='coerce').fillna(0)
        
        # Standardize currency
        if 'Currency' in df.columns:
            df['Currency'] = df['Currency'].str.upper().fillna('CAD')
        
        return df
    
    def normalize_email_usage(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize EmailUsage dataframe."""
        if df.empty:
            return df
        
        # Ensure required columns
        required_cols = {
            'UserPrincipalName': '',
            'SendCount': 0,
            'ReadCount': 0,
            'ReceivedCount': 0,
            'ReportPeriod': 'D30',
            'SnapshotDate': None
        }
        
        for col, default in required_cols.items():
            if col not in df.columns:
                df[col] = default
        
        # Standardize dates
        if 'SnapshotDate' in df.columns:
            df['SnapshotDate'] = pd.to_datetime(df['SnapshotDate'], errors='coerce').dt.date
        
        # Ensure numeric columns
        numeric_cols = ['SendCount', 'ReadCount', 'ReceivedCount']
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        
        return df
    
    def normalize_teams_usage(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize TeamsUsage dataframe."""
        if df.empty:
            return df
        
        # Ensure required columns
        required_cols = {
            'UserPrincipalName': '',
            'ChatMessages': 0,
            'MeetingsOrganized': 0,
            'Calls': 0,
            'ReportPeriod': 'D30',
            'SnapshotDate': None
        }
        
        for col, default in required_cols.items():
            if col not in df.columns:
                df[col] = default
        
        # Standardize dates
        if 'SnapshotDate' in df.columns:
            df['SnapshotDate'] = pd.to_datetime(df['SnapshotDate'], errors='coerce').dt.date
        
        # Ensure numeric columns
        numeric_cols = ['ChatMessages', 'MeetingsOrganized', 'Calls']
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        
        return df
    
    def normalize_sharepoint_usage(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize SharePointUsage dataframe."""
        if df.empty:
            return df
        
        # Ensure required columns
        required_cols = {
            'SiteId': '',
            'FileCount': 0,
            'ActiveUsers': 0,
            'ReportPeriod': 'D30',
            'SnapshotDate': None
        }
        
        for col, default in required_cols.items():
            if col not in df.columns:
                df[col] = default
        
        # Standardize dates
        if 'SnapshotDate' in df.columns:
            df['SnapshotDate'] = pd.to_datetime(df['SnapshotDate'], errors='coerce').dt.date
        
        # Ensure numeric columns
        numeric_cols = ['FileCount', 'ActiveUsers']
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        
        return df
    
    def normalize_onedrive_usage(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize OneDriveUsage dataframe."""
        if df.empty:
            return df
        
        # Ensure required columns
        required_cols = {
            'UserPrincipalName': '',
            'ActiveFileCount': 0,
            'StorageUsedGB': 0.0,
            'ReportPeriod': 'D30',
            'SnapshotDate': None
        }
        
        for col, default in required_cols.items():
            if col not in df.columns:
                df[col] = default
        
        # Standardize dates
        if 'SnapshotDate' in df.columns:
            df['SnapshotDate'] = pd.to_datetime(df['SnapshotDate'], errors='coerce').dt.date
        
        # Ensure numeric columns
        numeric_cols = ['ActiveFileCount', 'StorageUsedGB']
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        
        return df
    
    def normalize_call_records(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize PSTNCallRecords dataframe."""
        if df.empty:
            return df
        
        # Ensure required columns
        required_cols = {
            'CallId': '',
            'Caller': '',
            'Callee': '',
            'StartTime': None,
            'DurationMinutes': 0.0,
            'Modality': 'audio',
            'IsPSTN': False,
            'SnapshotDate': None
        }
        
        for col, default in required_cols.items():
            if col not in df.columns:
                df[col] = default
        
        # Standardize dates
        if 'StartTime' in df.columns:
            df['StartTime'] = pd.to_datetime(df['StartTime'], errors='coerce')
        if 'SnapshotDate' in df.columns:
            df['SnapshotDate'] = pd.to_datetime(df['SnapshotDate'], errors='coerce').dt.date
        
        # Ensure numeric columns
        if 'DurationMinutes' in df.columns:
            df['DurationMinutes'] = pd.to_numeric(df['DurationMinutes'], errors='coerce').fillna(0)
        
        # Ensure boolean column
        if 'IsPSTN' in df.columns:
            df['IsPSTN'] = df['IsPSTN'].astype(bool)
        
        return df
    
    def normalize_licenses(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize Licenses dataframe."""
        if df.empty:
            return df
        
        # Ensure required columns
        required_cols = {
            'UserPrincipalName': '',
            'AssignedSKUs': '',
            'SnapshotDate': None
        }
        
        for col, default in required_cols.items():
            if col not in df.columns:
                df[col] = default
        
        # Standardize dates
        if 'SnapshotDate' in df.columns:
            df['SnapshotDate'] = pd.to_datetime(df['SnapshotDate'], errors='coerce').dt.date
        
        return df
    
    def normalize_all(self, data_dir: str, output_dir: Optional[str] = None) -> Dict[str, pd.DataFrame]:
        """Normalize all data files in the directory."""
        data_path = Path(data_dir)
        if output_dir:
            output_path = Path(output_dir)
        else:
            output_path = data_path
        
        output_path.mkdir(parents=True, exist_ok=True)
        
        normalized = {}
        
        # Normalize each file type
        file_mappings = {
            'InvoiceLines.xlsx': ('InvoiceLines', self.normalize_invoice_lines),
            'AzureUsage.xlsx': ('AzureUsage', self.normalize_azure_usage),
            'EmailUsage.xlsx': ('EmailUsage', self.normalize_email_usage),
            'TeamsUsage.xlsx': ('TeamsUsage', self.normalize_teams_usage),
            'SharePointUsage.xlsx': ('SharePointUsage', self.normalize_sharepoint_usage),
            'OneDriveUsage.xlsx': ('OneDriveUsage', self.normalize_onedrive_usage),
            'PSTNCallRecords.xlsx': ('PSTNCallRecords', self.normalize_call_records),
            'Licenses.xlsx': ('Licenses', self.normalize_licenses)
        }
        
        for filename, (name, normalizer_func) in file_mappings.items():
            file_path = data_path / filename
            if file_path.exists():
                try:
                    df = pd.read_excel(file_path)
                    normalized_df = normalizer_func(df)
                    normalized[name] = normalized_df
                    
                    # Save normalized version
                    output_file = output_path / filename
                    normalized_df.to_excel(output_file, index=False, sheet_name=name)
                    logger.info(f"Normalized {name}: {len(normalized_df)} rows")
                except Exception as e:
                    logger.error(f"Error normalizing {filename}: {e}")
            else:
                logger.warning(f"File not found: {file_path}")
        
        return normalized


def main():
    """Main entry point."""
    normalizer = DataNormalizer()
    normalized = normalizer.normalize_all('./data')
    
    for name, df in normalized.items():
        print(f"{name}: {len(df)} rows")
        if len(df) > 0:
            print(df.head())


if __name__ == "__main__":
    main()

