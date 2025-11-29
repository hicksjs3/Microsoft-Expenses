"""
Anomaly detection for cost spikes.
Detects unusual consumption or billing anomalies using statistical methods.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional
import pandas as pd
import numpy as np
from loguru import logger

from infra.config_loader import load_config


class AnomalyDetector:
    """Detects cost anomalies and spikes."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        self.config = load_config(config_path)
        self.sigma_threshold = self.config.get('cost_spike_threshold_sigma', 3)
        self.percent_threshold = self.config.get('cost_spike_threshold_percent', 20)
        
    def detect_cost_spikes(self, azure_df: pd.DataFrame, 
                          invoice_df: pd.DataFrame) -> pd.DataFrame:
        """Detect cost spikes using z-score and percentage change."""
        anomalies = []
        
        # Analyze Azure costs by day
        if not azure_df.empty and 'UsageDate' in azure_df.columns:
            azure_daily = azure_df.groupby('UsageDate')['PreTaxCost'].sum().reset_index()
            azure_daily = azure_daily.sort_values('UsageDate')
            
            # Calculate z-score
            mean_cost = azure_daily['PreTaxCost'].mean()
            std_cost = azure_daily['PreTaxCost'].std()
            
            if std_cost > 0:
                azure_daily['ZScore'] = (azure_daily['PreTaxCost'] - mean_cost) / std_cost
                
                # Flag anomalies (>3 sigma)
                spike_days = azure_daily[azure_daily['ZScore'] > self.sigma_threshold]
                
                for _, row in spike_days.iterrows():
                    anomalies.append({
                        'AnomalyId': f'SPIKE_AZURE_{row["UsageDate"]}',
                        'Type': 'Cost Spike',
                        'Service': 'Azure',
                        'Date': row['UsageDate'],
                        'Amount': row['PreTaxCost'],
                        'ZScore': row['ZScore'],
                        'PercentAboveMean': ((row['PreTaxCost'] - mean_cost) / mean_cost * 100) if mean_cost > 0 else 0,
                        'RootCause': 'Unknown - Review Azure activity logs',
                        'Severity': 'High' if row['ZScore'] > 4 else 'Medium',
                        'SnapshotDate': datetime.now().date()
                    })
            
            # Calculate day-over-day percentage change
            azure_daily['DayOverDayChange'] = azure_daily['PreTaxCost'].pct_change() * 100
            spike_changes = azure_daily[
                (azure_daily['DayOverDayChange'] > self.percent_threshold) |
                (azure_daily['DayOverDayChange'] < -self.percent_threshold)
            ]
            
            for _, row in spike_changes.iterrows():
                if pd.notna(row['DayOverDayChange']):
                    anomalies.append({
                        'AnomalyId': f'CHANGE_AZURE_{row["UsageDate"]}',
                        'Type': 'Day-over-Day Change',
                        'Service': 'Azure',
                        'Date': row['UsageDate'],
                        'Amount': row['PreTaxCost'],
                        'DayOverDayChange': row['DayOverDayChange'],
                        'RootCause': 'Unknown - Review Azure activity logs',
                        'Severity': 'Medium',
                        'SnapshotDate': datetime.now().date()
                    })
        
        # Analyze invoice costs by month
        if not invoice_df.empty and 'BillingDate' in invoice_df.columns:
            invoice_monthly = invoice_df.groupby('BillingDate')['TotalAmount'].sum().reset_index()
            invoice_monthly = invoice_monthly.sort_values('BillingDate')
            
            if len(invoice_monthly) > 1:
                # Calculate month-over-month change
                invoice_monthly['MonthOverMonthChange'] = invoice_monthly['TotalAmount'].pct_change() * 100
                
                spike_months = invoice_monthly[
                    (invoice_monthly['MonthOverMonthChange'] > self.percent_threshold) |
                    (invoice_monthly['MonthOverMonthChange'] < -self.percent_threshold)
                ]
                
                for _, row in spike_months.iterrows():
                    if pd.notna(row['MonthOverMonthChange']):
                        anomalies.append({
                            'AnomalyId': f'CHANGE_INVOICE_{row["BillingDate"]}',
                            'Type': 'Month-over-Month Change',
                            'Service': 'Microsoft 365',
                            'Date': row['BillingDate'],
                            'Amount': row['TotalAmount'],
                            'MonthOverMonthChange': row['MonthOverMonthChange'],
                            'RootCause': 'Unknown - Review license changes and usage',
                            'Severity': 'Medium',
                            'SnapshotDate': datetime.now().date()
                        })
        
        return pd.DataFrame(anomalies)
    
    def detect_service_anomalies(self, azure_df: pd.DataFrame) -> pd.DataFrame:
        """Detect anomalies by service (new services, unusual usage)."""
        anomalies = []
        
        if azure_df.empty:
            return pd.DataFrame()
        
        # Group by service and date
        service_daily = azure_df.groupby(['ServiceName', 'UsageDate'])['PreTaxCost'].sum().reset_index()
        
        # Find services with sudden appearance or spike
        for service in service_daily['ServiceName'].unique():
            service_data = service_daily[service_daily['ServiceName'] == service].sort_values('UsageDate')
            
            if len(service_data) > 1:
                # Check for sudden appearance (first day with significant cost)
                first_day = service_data.iloc[0]
                if first_day['PreTaxCost'] > 100:  # Threshold
                    anomalies.append({
                        'AnomalyId': f'NEW_SERVICE_{service}_{first_day["UsageDate"]}',
                        'Type': 'New Service',
                        'Service': service,
                        'Date': first_day['UsageDate'],
                        'Amount': first_day['PreTaxCost'],
                        'RootCause': f'New service {service} appeared with significant cost',
                        'Severity': 'Low',
                        'SnapshotDate': datetime.now().date()
                    })
        
        return pd.DataFrame(anomalies)
    
    def generate_all_anomalies(self, data_dir: str, output_path: Optional[str] = None) -> pd.DataFrame:
        """Generate complete anomaly detection report."""
        data_path = Path(data_dir)
        
        all_anomalies = []
        
        # Load data
        azure_df = pd.read_excel(data_path / 'AzureUsage.xlsx') if (data_path / 'AzureUsage.xlsx').exists() else pd.DataFrame()
        invoice_df = pd.read_excel(data_path / 'InvoiceLines.xlsx') if (data_path / 'InvoiceLines.xlsx').exists() else pd.DataFrame()
        
        # Detect cost spikes
        spike_anomalies = self.detect_cost_spikes(azure_df, invoice_df)
        if not spike_anomalies.empty:
            all_anomalies.append(spike_anomalies)
        
        # Detect service anomalies
        service_anomalies = self.detect_service_anomalies(azure_df)
        if not service_anomalies.empty:
            all_anomalies.append(service_anomalies)
        
        # Combine all anomalies
        if all_anomalies:
            combined_df = pd.concat(all_anomalies, ignore_index=True)
            
            # Remove duplicates
            combined_df = combined_df.drop_duplicates(subset=['AnomalyId'], keep='first')
            
            if output_path:
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                combined_df.to_excel(output_path, index=False, sheet_name='Anomalies')
                logger.info(f"Saved {len(combined_df)} anomalies to {output_path}")
            
            return combined_df
        else:
            logger.info("No anomalies detected")
            return pd.DataFrame()


def main():
    """Main entry point."""
    detector = AnomalyDetector()
    df = detector.generate_all_anomalies('./data', './output/Anomalies.xlsx')
    print(f"Detected {len(df)} anomalies")
    if len(df) > 0:
        print(df.head())


if __name__ == "__main__":
    main()

