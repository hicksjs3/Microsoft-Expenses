"""
Send Teams notifications with budget alerts and cost summaries.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
import pandas as pd
import requests
from loguru import logger

from infra.config_loader import load_config


class TeamsNotifier:
    """Sends Teams notifications via webhook."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        self.config = load_config(config_path)
        self.webhook_url = self.config.get('teams_webhook_url', '')
        
    def send_budget_alert(self, current_cost: float, budget: float, 
                         service: str = "Total") -> bool:
        """Send budget threshold alert to Teams."""
        if not self.webhook_url:
            logger.warning("Teams webhook URL not configured")
            return False
        
        utilization_percent = (current_cost / budget * 100) if budget > 0 else 0
        
        # Create adaptive card
        card = {
            "type": "message",
            "attachments": [{
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": {
                    "type": "AdaptiveCard",
                    "version": "1.4",
                    "body": [
                        {
                            "type": "TextBlock",
                            "size": "Large",
                            "weight": "Bolder",
                            "text": f"Budget Alert: {service}",
                            "color": "Attention" if utilization_percent >= 80 else "Default"
                        },
                        {
                            "type": "FactSet",
                            "facts": [
                                {
                                    "title": "Current Cost",
                                    "value": f"${current_cost:,.2f} CAD"
                                },
                                {
                                    "title": "Budget",
                                    "value": f"${budget:,.2f} CAD"
                                },
                                {
                                    "title": "Utilization",
                                    "value": f"{utilization_percent:.1f}%"
                                },
                                {
                                    "title": "Remaining",
                                    "value": f"${budget - current_cost:,.2f} CAD"
                                }
                            ]
                        }
                    ],
                    "actions": [
                        {
                            "type": "Action.OpenUrl",
                            "title": "View Dashboard",
                            "url": self.config.get('powerbi_workspace', '')
                        }
                    ]
                }
            }]
        }
        
        try:
            response = requests.post(self.webhook_url, json=card)
            response.raise_for_status()
            logger.info(f"Budget alert sent to Teams for {service}")
            return True
        except Exception as e:
            logger.error(f"Error sending Teams notification: {e}")
            return False
    
    def send_cost_summary(self, data_dir: str, pdf_path: Optional[str] = None) -> bool:
        """Send monthly cost summary to Teams."""
        if not self.webhook_url:
            logger.warning("Teams webhook URL not configured")
            return False
        
        data_path = Path(data_dir)
        
        # Calculate totals
        invoice_df = pd.read_excel(data_path / 'InvoiceLines.xlsx') if (data_path / 'InvoiceLines.xlsx').exists() else pd.DataFrame()
        azure_df = pd.read_excel(data_path / 'AzureUsage.xlsx') if (data_path / 'AzureUsage.xlsx').exists() else pd.DataFrame()
        
        invoice_total = invoice_df['TotalAmount'].sum() if not invoice_df.empty else 0
        azure_total = azure_df['PreTaxCost'].sum() * 30 if not azure_df.empty else 0
        total_cost = invoice_total + azure_total
        
        # Create adaptive card
        card = {
            "type": "message",
            "attachments": [{
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": {
                    "type": "AdaptiveCard",
                    "version": "1.4",
                    "body": [
                        {
                            "type": "TextBlock",
                            "size": "Large",
                            "weight": "Bolder",
                            "text": "Monthly Cost Summary"
                        },
                        {
                            "type": "FactSet",
                            "facts": [
                                {
                                    "title": "Total Cost",
                                    "value": f"${total_cost:,.2f} CAD"
                                },
                                {
                                    "title": "Invoice Costs",
                                    "value": f"${invoice_total:,.2f} CAD"
                                },
                                {
                                    "title": "Azure Costs",
                                    "value": f"${azure_total:,.2f} CAD"
                                },
                                {
                                    "title": "Report Date",
                                    "value": datetime.now().strftime('%B %d, %Y')
                                }
                            ]
                        }
                    ],
                    "actions": [
                        {
                            "type": "Action.OpenUrl",
                            "title": "View Full Report",
                            "url": pdf_path if pdf_path else ""
                        }
                    ]
                }
            }]
        }
        
        try:
            response = requests.post(self.webhook_url, json=card)
            response.raise_for_status()
            logger.info("Cost summary sent to Teams")
            return True
        except Exception as e:
            logger.error(f"Error sending Teams notification: {e}")
            return False
    
    def check_and_send_alerts(self, data_dir: str) -> Dict[str, bool]:
        """Check budget thresholds and send alerts if exceeded."""
        results = {}
        
        data_path = Path(data_dir)
        budgets = self.config.get('monthly_budget_by_service', {})
        threshold_percent = self.config.get('budget_threshold_percent', 80)
        
        # Load cost data
        invoice_df = pd.read_excel(data_path / 'InvoiceLines.xlsx') if (data_path / 'InvoiceLines.xlsx').exists() else pd.DataFrame()
        
        # Check each service budget
        if not invoice_df.empty and 'Service' in invoice_df.columns:
            service_costs = invoice_df.groupby('Service')['TotalAmount'].sum()
            
            for service, budget in budgets.items():
                current_cost = service_costs.get(service, 0)
                utilization = (current_cost / budget * 100) if budget > 0 else 0
                
                if utilization >= threshold_percent:
                    success = self.send_budget_alert(current_cost, budget, service)
                    results[service] = success
        
        # Check total budget
        total_budget = sum(budgets.values())
        if total_budget > 0:
            invoice_total = invoice_df['TotalAmount'].sum() if not invoice_df.empty else 0
            azure_df = pd.read_excel(data_path / 'AzureUsage.xlsx') if (data_path / 'AzureUsage.xlsx').exists() else pd.DataFrame()
            azure_total = azure_df['PreTaxCost'].sum() * 30 if not azure_df.empty else 0
            total_cost = invoice_total + azure_total
            
            utilization = (total_cost / total_budget * 100) if total_budget > 0 else 0
            if utilization >= threshold_percent:
                success = self.send_budget_alert(total_cost, total_budget, "Total")
                results['Total'] = success
        
        return results


def main():
    """Main entry point."""
    notifier = TeamsNotifier()
    
    # Send cost summary
    notifier.send_cost_summary('./data')
    
    # Check and send alerts
    alerts = notifier.check_and_send_alerts('./data')
    print(f"Sent {sum(alerts.values())} alerts")


if __name__ == "__main__":
    main()

