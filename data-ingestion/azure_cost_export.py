"""
Export Azure cost data from Cost Management API.
Queries usage details for the last 90 days and filters by Canadian regions.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional
import pandas as pd
from azure.identity import DefaultAzureCredential, InteractiveBrowserCredential
from azure.mgmt.costmanagement import CostManagementClient
from azure.mgmt.costmanagement.models import QueryDefinition, QueryTimePeriod, QueryDataset, QueryAggregation, GranularityType
from loguru import logger

from infra.auth_helper import AuthHelper
from infra.config_loader import load_config


class AzureCostExporter:
    """Exports Azure cost data from Cost Management API."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        self.config = load_config(config_path)
        self.auth_helper = AuthHelper(config_path)
        self.subscription_ids = self.config.get('azure_subscription_ids', [])
        self.canadian_regions = self.config.get('canadian_regions', ['canadacentral', 'canadaeast'])
        self.lookback_days = self.config.get('lookback_days', 90)
        
    def get_azure_credential(self):
        """Get Azure credential."""
        return self.auth_helper.get_azure_credential()
    
    def export_usage_details(self, subscription_id: str, start_date: Optional[datetime] = None,
                             end_date: Optional[datetime] = None,
                             output_path: Optional[str] = None) -> pd.DataFrame:
        """Export usage details for a subscription."""
        if start_date is None:
            start_date = datetime.now() - timedelta(days=self.lookback_days)
        if end_date is None:
            end_date = datetime.now()
        
        logger.info(f"Exporting Azure costs for subscription {subscription_id} from {start_date.date()} to {end_date.date()}")
        
        credential = self.get_azure_credential()
        client = CostManagementClient(credential)
        
        # Define query parameters
        time_period = QueryTimePeriod(
            from_property=start_date,
            to=end_date
        )
        
        # Aggregations for cost data
        aggregations = {
            'totalCost': QueryAggregation(
                name='PreTaxCost',
                function='Sum'
            )
        }
        
        # Group by dimensions
        grouping = [
            {'name': 'ServiceName', 'type': 'Dimension'},
            {'name': 'MeterCategory', 'type': 'Dimension'},
            {'name': 'ResourceId', 'type': 'Dimension'},
            {'name': 'ResourceGroup', 'type': 'Dimension'},
            {'name': 'ResourceLocation', 'type': 'Dimension'},
            {'name': 'Date', 'type': 'Dimension'}
        ]
        
        dataset = QueryDataset(
            granularity=GranularityType.daily,
            aggregation=aggregations,
            grouping=grouping
        )
        
        query_definition = QueryDefinition(
            type='Usage',
            timeframe='Custom',
            time_period=time_period,
            dataset=dataset
        )
        
        usage_records = []
        
        try:
            # Query usage details
            scope = f"/subscriptions/{subscription_id}"
            query_result = client.query.usage(scope=scope, parameters=query_definition)
            
            # Process results
            if query_result and hasattr(query_result, 'rows'):
                for row in query_result.rows:
                    # Row format: [Date, ServiceName, MeterCategory, ResourceId, ResourceGroup, ResourceLocation, PreTaxCost, Currency]
                    if len(row) >= 7:
                        usage_date = row[0] if isinstance(row[0], datetime) else datetime.fromisoformat(str(row[0]))
                        service_name = str(row[1]) if len(row) > 1 else 'Unknown'
                        meter_category = str(row[2]) if len(row) > 2 else 'Unknown'
                        resource_id = str(row[3]) if len(row) > 3 else ''
                        resource_group = str(row[4]) if len(row) > 4 else ''
                        resource_location = str(row[5]) if len(row) > 5 else ''
                        pre_tax_cost = float(row[6]) if len(row) > 6 and row[6] else 0.0
                        currency = str(row[7]) if len(row) > 7 else 'CAD'
                        
                        # Filter by Canadian regions if specified
                        if self.canadian_regions and resource_location:
                            resource_location_lower = resource_location.lower()
                            if not any(region.lower() in resource_location_lower for region in self.canadian_regions):
                                # Skip non-Canadian resources if filtering is enabled
                                if self.config.get('canadian_storage_only', True):
                                    continue
                        
                        # Extract tags (if available in additional columns)
                        tags = {}
                        if len(row) > 8:
                            # Tags might be in a separate column or as JSON
                            tags_raw = row[8] if len(row) > 8 else {}
                            if isinstance(tags_raw, dict):
                                tags = tags_raw
                            elif isinstance(tags_raw, str):
                                try:
                                    tags = json.loads(tags_raw)
                                except:
                                    tags = {}
                        
                        usage_records.append({
                            'UsageDate': usage_date.date() if isinstance(usage_date, datetime) else usage_date,
                            'ServiceName': service_name,
                            'MeterCategory': meter_category,
                            'ResourceId': resource_id,
                            'ResourceGroup': resource_group,
                            'ResourceLocation': resource_location,
                            'Tags': json.dumps(tags) if tags else '',
                            'PreTaxCost': pre_tax_cost,
                            'Currency': currency,
                            'SubscriptionId': subscription_id
                        })
            
            df = pd.DataFrame(usage_records)
            
            if output_path:
                output_path = Path(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                df.to_excel(output_path, index=False, sheet_name='AzureUsage')
                logger.info(f"Saved {len(df)} Azure usage records to {output_path}")
            
            return df
            
        except Exception as e:
            logger.error(f"Error exporting Azure costs: {e}")
            logger.exception(e)
            return pd.DataFrame()
    
    def export_all_subscriptions(self, output_path: Optional[str] = None) -> pd.DataFrame:
        """Export costs for all configured subscriptions."""
        if not self.subscription_ids:
            logger.warning("No Azure subscription IDs configured")
            return pd.DataFrame()
        
        if output_path is None:
            output_path = Path(self.config.get('local_data_path', './data')) / 'AzureUsage.xlsx'
        else:
            output_path = Path(output_path)
        
        all_dfs = []
        
        for sub_id in self.subscription_ids:
            logger.info(f"Processing subscription {sub_id}")
            df = self.export_usage_details(sub_id)
            if not df.empty:
                all_dfs.append(df)
        
        if all_dfs:
            combined_df = pd.concat(all_dfs, ignore_index=True)
            
            output_path.parent.mkdir(parents=True, exist_ok=True)
            combined_df.to_excel(output_path, index=False, sheet_name='AzureUsage')
            logger.info(f"Saved combined Azure usage ({len(combined_df)} records) to {output_path}")
            
            return combined_df
        else:
            logger.warning("No Azure usage data collected")
            return pd.DataFrame()


def main():
    """Main entry point."""
    exporter = AzureCostExporter()
    df = exporter.export_all_subscriptions()
    print(f"Exported {len(df)} Azure usage records")
    if len(df) > 0:
        print(df.head())


if __name__ == "__main__":
    main()

