"""
Azure cost optimization recommendations.
Rightsizing, schedules, commitments, and storage lifecycle management.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional
import pandas as pd
from loguru import logger

from infra.config_loader import load_config


class AzureOptimizer:
    """Generates Azure cost optimization recommendations."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        self.config = load_config(config_path)
        
    def recommend_azure_rightsizing(self, azure_df: pd.DataFrame) -> pd.DataFrame:
        """Detect VMs with low utilization or anomalously high cost per day."""
        recommendations = []
        
        if azure_df.empty:
            return pd.DataFrame()
        
        # Filter for Virtual Machines
        vm_df = azure_df[azure_df['ServiceName'] == 'Virtual Machines'].copy()
        
        if vm_df.empty:
            logger.info("No Virtual Machine usage found")
            return pd.DataFrame()
        
        # Group by ResourceId to get daily costs
        vm_daily_costs = vm_df.groupby(['ResourceId', 'UsageDate'])['PreTaxCost'].sum().reset_index()
        vm_avg_daily_cost = vm_daily_costs.groupby('ResourceId')['PreTaxCost'].mean().reset_index()
        vm_avg_daily_cost.columns = ['ResourceId', 'AvgDailyCost']
        
        # Calculate monthly cost estimate
        vm_avg_daily_cost['MonthlyCostEstimate'] = vm_avg_daily_cost['AvgDailyCost'] * 30
        
        # Get resource details
        vm_details = vm_df[['ResourceId', 'ResourceGroup', 'Tags']].drop_duplicates()
        vm_analysis = vm_avg_daily_cost.merge(vm_details, on='ResourceId', how='left')
        
        # Flag high-cost VMs for rightsizing review
        # Threshold: >$100/month or top 10% by cost
        cost_threshold = vm_analysis['MonthlyCostEstimate'].quantile(0.9)
        
        for _, row in vm_analysis.iterrows():
            resource_id = row['ResourceId']
            monthly_cost = row['MonthlyCostEstimate']
            resource_group = row.get('ResourceGroup', 'Unknown')
            
            # Extract VM size from resource ID (simplified)
            # In production, would query Azure API for actual VM size
            current_sku = 'Unknown'  # Would be populated from Azure API
            
            if monthly_cost > max(100, cost_threshold):
                # Recommend rightsizing review
                # Estimate 30% savings potential (conservative)
                potential_savings = monthly_cost * 0.3
                
                recommendations.append({
                    'ResourceId': resource_id,
                    'ResourceGroup': resource_group,
                    'CurrentSKU': current_sku,
                    'ProposedSKU': 'Review Required',
                    'CurrentMonthlyCost': monthly_cost,
                    'MonthlySavings': potential_savings,
                    'AnnualizedSavings': potential_savings * 12,
                    'Risk': 'Medium',
                    'Mitigation': 'Review VM utilization metrics. Consider downsize if CPU/Memory < 50% sustained. Test in non-prod first.',
                    'RecommendationType': 'Rightsizing',
                    'SnapshotDate': datetime.now().date()
                })
        
        return pd.DataFrame(recommendations)
    
    def recommend_schedules(self, azure_df: pd.DataFrame) -> pd.DataFrame:
        """Propose start/stop schedules for dev/test workloads."""
        recommendations = []
        
        if azure_df.empty:
            return pd.DataFrame()
        
        # Identify dev/test resources by tags or naming
        dev_test_keywords = ['dev', 'test', 'qa', 'staging', 'sandbox']
        
        # Filter for VMs and other compute resources
        compute_df = azure_df[
            azure_df['ServiceName'].isin(['Virtual Machines', 'App Service', 'Container Instances'])
        ].copy()
        
        if compute_df.empty:
            return pd.DataFrame()
        
        # Group by resource
        resource_costs = compute_df.groupby('ResourceId')['PreTaxCost'].sum().reset_index()
        resource_details = compute_df[['ResourceId', 'ResourceGroup', 'Tags']].drop_duplicates()
        resource_analysis = resource_costs.merge(resource_details, on='ResourceId', how='left')
        
        for _, row in resource_analysis.iterrows():
            resource_id = row['ResourceId']
            resource_group = row.get('ResourceGroup', '')
            tags = row.get('Tags', '')
            
            # Check if resource appears to be dev/test
            is_dev_test = False
            resource_lower = resource_id.lower() + resource_group.lower() + str(tags).lower()
            
            for keyword in dev_test_keywords:
                if keyword in resource_lower:
                    is_dev_test = True
                    break
            
            if is_dev_test:
                # Estimate savings from running only during business hours (8am-6pm, Mon-Fri)
                # Assume 40% of time is business hours
                monthly_cost = row['PreTaxCost'] * 30  # Rough estimate
                potential_savings = monthly_cost * 0.6  # 60% savings from off-hours shutdown
                
                recommendations.append({
                    'ResourceId': resource_id,
                    'ResourceGroup': resource_group,
                    'CurrentSchedule': 'Always On',
                    'ProposedSchedule': 'Mon-Fri 8am-6pm ET',
                    'MonthlySavings': potential_savings,
                    'AnnualizedSavings': potential_savings * 12,
                    'Risk': 'Low',
                    'Mitigation': 'Implement Azure Automation runbook for scheduled start/stop. Test with one resource first.',
                    'RecommendationType': 'Schedule',
                    'SnapshotDate': datetime.now().date()
                })
        
        return pd.DataFrame(recommendations)
    
    def recommend_commitments(self, azure_df: pd.DataFrame) -> pd.DataFrame:
        """Suggest Savings Plans/Reserved Instances for always-on baselines."""
        recommendations = []
        
        if azure_df.empty:
            return pd.DataFrame()
        
        # Analyze last 90 days of steady usage
        lookback_days = 90
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=lookback_days)
        
        # Filter for always-on resources (compute services)
        compute_services = ['Virtual Machines', 'App Service', 'SQL Database', 'Azure Database']
        compute_df = azure_df[
            (azure_df['ServiceName'].isin(compute_services)) &
            (pd.to_datetime(azure_df['UsageDate']) >= pd.Timestamp(start_date))
        ].copy()
        
        if compute_df.empty:
            return pd.DataFrame()
        
        # Group by service and calculate average daily cost
        service_daily = compute_df.groupby(['ServiceName', 'UsageDate'])['PreTaxCost'].sum().reset_index()
        service_avg_daily = service_daily.groupby('ServiceName')['PreTaxCost'].mean().reset_index()
        service_avg_daily.columns = ['ServiceName', 'AvgDailyCost']
        service_avg_daily['MonthlyCost'] = service_avg_daily['AvgDailyCost'] * 30
        
        # Recommend Reserved Instances for services with consistent usage >$100/month
        for _, row in service_avg_daily.iterrows():
            service = row['ServiceName']
            monthly_cost = row['MonthlyCost']
            
            if monthly_cost > 100:
                # Estimate 30-40% savings with 1-year RI
                potential_savings = monthly_cost * 0.35
                
                recommendations.append({
                    'ServiceName': service,
                    'CurrentMonthlyCost': monthly_cost,
                    'CommitmentType': 'Reserved Instance (1-year)',
                    'MonthlySavings': potential_savings,
                    'AnnualizedSavings': potential_savings * 12,
                    'Risk': 'Low',
                    'Mitigation': 'Purchase RI for baseline capacity. Use Savings Plan for variable workloads.',
                    'RecommendationType': 'Commitment',
                    'SnapshotDate': datetime.now().date()
                })
        
        return pd.DataFrame(recommendations)
    
    def recommend_storage_lifecycle(self, azure_df: pd.DataFrame) -> pd.DataFrame:
        """Hot->Cool->Archive tiering; orphaned assets cleanup."""
        recommendations = []
        
        if azure_df.empty:
            return pd.DataFrame()
        
        # Filter for storage services
        storage_services = ['Storage', 'Blob Storage', 'File Storage']
        storage_df = azure_df[azure_df['ServiceName'].isin(storage_services)].copy()
        
        if storage_df.empty:
            return pd.DataFrame()
        
        # Group by resource to identify high-cost storage
        storage_costs = storage_df.groupby('ResourceId')['PreTaxCost'].sum().reset_index()
        storage_details = storage_df[['ResourceId', 'ResourceGroup', 'Tags']].drop_duplicates()
        storage_analysis = storage_costs.merge(storage_details, on='ResourceId', how='left')
        
        # Identify storage that could be tiered down
        # Threshold: >$50/month
        for _, row in storage_analysis.iterrows():
            resource_id = row['ResourceId']
            monthly_cost = row['PreTaxCost'] * 30  # Rough estimate
            
            if monthly_cost > 50:
                # Estimate 40-60% savings from tiering to Cool/Archive
                potential_savings = monthly_cost * 0.5
                
                recommendations.append({
                    'ResourceId': resource_id,
                    'ResourceGroup': row.get('ResourceGroup', 'Unknown'),
                    'CurrentTier': 'Hot',
                    'ProposedTier': 'Cool/Archive',
                    'CurrentMonthlyCost': monthly_cost,
                    'MonthlySavings': potential_savings,
                    'AnnualizedSavings': potential_savings * 12,
                    'Risk': 'Low',
                    'Mitigation': 'Review access patterns. Move infrequently accessed data to Cool tier (>30 days), Archive for >90 days.',
                    'RecommendationType': 'Storage Lifecycle',
                    'SnapshotDate': datetime.now().date()
                })
        
        return pd.DataFrame(recommendations)
    
    def generate_all_recommendations(self, data_dir: str, output_path: Optional[str] = None) -> pd.DataFrame:
        """Generate all Azure optimization recommendations."""
        data_path = Path(data_dir)
        
        # Load Azure usage data
        azure_df = pd.read_excel(data_path / 'AzureUsage.xlsx') if (data_path / 'AzureUsage.xlsx').exists() else pd.DataFrame()
        
        if azure_df.empty:
            logger.warning("No Azure usage data found")
            return pd.DataFrame()
        
        # Generate recommendations
        all_recommendations = []
        
        # Rightsizing
        rightsizing_recs = self.recommend_azure_rightsizing(azure_df)
        if not rightsizing_recs.empty:
            all_recommendations.append(rightsizing_recs)
        
        # Schedules
        schedule_recs = self.recommend_schedules(azure_df)
        if not schedule_recs.empty:
            all_recommendations.append(schedule_recs)
        
        # Commitments
        commitment_recs = self.recommend_commitments(azure_df)
        if not commitment_recs.empty:
            all_recommendations.append(commitment_recs)
        
        # Storage lifecycle
        storage_recs = self.recommend_storage_lifecycle(azure_df)
        if not storage_recs.empty:
            all_recommendations.append(storage_recs)
        
        # Combine all recommendations
        if all_recommendations:
            combined_df = pd.concat(all_recommendations, ignore_index=True)
            
            if output_path:
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                combined_df.to_excel(output_path, index=False, sheet_name='AzureRecommendations')
                logger.info(f"Saved {len(combined_df)} Azure recommendations to {output_path}")
            
            return combined_df
        else:
            logger.info("No Azure recommendations generated")
            return pd.DataFrame()


def main():
    """Main entry point."""
    optimizer = AzureOptimizer()
    df = optimizer.generate_all_recommendations('./data', './output/Azure_Recommendations.xlsx')
    print(f"Generated {len(df)} recommendations")
    if len(df) > 0:
        print(df.head())


if __name__ == "__main__":
    main()

