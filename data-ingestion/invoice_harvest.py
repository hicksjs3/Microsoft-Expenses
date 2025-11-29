"""
Harvest Microsoft invoice data from Outlook emails.
Extracts invoice numbers, amounts, and billing dates, then fetches line items from Commerce API.
"""

import re
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
import pandas as pd
import requests
from loguru import logger

from infra.auth_helper import AuthHelper
from infra.config_loader import load_config


class InvoiceHarvester:
    """Harvests invoice data from Outlook emails and Commerce API."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        self.config = load_config(config_path)
        self.auth_helper = AuthHelper(config_path)
        self.graph_base_url = "https://graph.microsoft.com/v1.0"
        self.commerce_base_url = "https://api.partnercenter.microsoft.com/v1/invoices"
        self.invoice_mailbox = self.config.get('invoice_mailbox', None)
        
    def _get_invoice_token(self) -> str:
        """Get authentication token for invoice mailbox."""
        # The auth helper now handles matching accounts by base username
        # So we can just create an AuthHelper with the invoice mailbox email
        # and it will find the cached token if it's the same user
        if self.invoice_mailbox:
            invoice_auth = AuthHelper()
            invoice_auth.admin_email = self.invoice_mailbox
            return invoice_auth.get_graph_token()
        else:
            # Use admin account
            return self.auth_helper.get_graph_token()
    
    def get_invoice_emails(self) -> List[Dict[str, Any]]:
        """Fetch invoice emails from Outlook."""
        sender = self.config.get('invoice_email_sender', 'microsoft-noreply@microsoft.com')
        subject_filter = self.config.get('invoice_email_subject_contains', 'Your Microsoft invoice')
        
        invoices = []
        
        # Get token for the appropriate account (will prompt for jhicks@sensortechcanada.com if configured)
        token = self._get_invoice_token()
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        # Try multiple approaches to fetch messages
        # Approach 1: Use mailFolders/inbox/messages with simpler filter
        try:
            logger.info("Attempting to fetch invoice emails from inbox...")
            url = f"{self.graph_base_url}/me/mailFolders/inbox/messages"
            params = {
                "$select": "id,subject,receivedDateTime,body,bodyPreview,sender",
                "$orderby": "receivedDateTime desc",
                "$top": 1000  # Get more messages to find all invoices
            }
            
            # Also search other folders that might contain invoices
            search_folders = ['inbox', 'archive', 'sentitems']
            
            response = requests.get(url, headers=headers, params=params)
            response.raise_for_status()
            all_messages = response.json().get('value', [])
            
            logger.info(f"Retrieved {len(all_messages)} messages from inbox")
            
            # Filter client-side for invoice emails
            for msg in all_messages:
                msg_sender = msg.get('sender', {}).get('emailAddress', {}).get('address', '')
                msg_subject = msg.get('subject', '')
                
                # Check if message matches criteria
                if sender.lower() in msg_sender.lower() and subject_filter.lower() in msg_subject.lower():
                    invoice_data = self._parse_invoice_email(msg)
                    if invoice_data:
                        invoices.append(invoice_data)
            
            logger.info(f"Found {len(invoices)} invoice emails after filtering")
            
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 404:
                logger.warning("Inbox folder not found, trying alternative approach...")
                # Approach 2: Try messages endpoint with basic filter
                try:
                    url = f"{self.graph_base_url}/me/messages"
                    params = {
                        "$select": "id,subject,receivedDateTime,body,bodyPreview,sender",
                        "$orderby": "receivedDateTime desc",
                        "$top": 200
                    }
                    
                    response = requests.get(url, headers=headers, params=params)
                    response.raise_for_status()
                    all_messages = response.json().get('value', [])
                    
                    logger.info(f"Retrieved {len(all_messages)} messages")
                    
                    # Filter client-side
                    for msg in all_messages:
                        msg_sender = msg.get('sender', {}).get('emailAddress', {}).get('address', '')
                        msg_subject = msg.get('subject', '')
                        
                        if sender.lower() in msg_sender.lower() and subject_filter.lower() in msg_subject.lower():
                            invoice_data = self._parse_invoice_email(msg)
                            if invoice_data:
                                invoices.append(invoice_data)
                    
                    logger.info(f"Found {len(invoices)} invoice emails after filtering")
                    
                except Exception as e2:
                    logger.error(f"Alternative approach also failed: {e2}")
                    logger.warning("Continuing with empty invoice list - check Mail.Read permission")
                    return []
            else:
                logger.error(f"Error fetching invoice emails: {e}")
                logger.warning(f"HTTP {e.response.status_code}: {e.response.text[:200]}")
                # Don't raise - return empty list and continue with other data sources
                return []
        except Exception as e:
            logger.error(f"Unexpected error fetching invoice emails: {e}")
            logger.warning("Continuing without invoice data - check Mail.Read permission")
            return []
        
        return invoices
    
    def _parse_invoice_email(self, message: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Parse invoice email to extract invoice number, amount, and billing date."""
        body = message.get('body', {}).get('content', '')
        body_preview = message.get('bodyPreview', '')
        subject = message.get('subject', '')
        received_date = message.get('receivedDateTime')
        
        # Extract invoice number (try multiple patterns)
        invoice_number = None
        
        # Pattern 1: "Invoice Number: 12345" or "Invoice #12345"
        patterns = [
            r'invoice[:\s#]+([A-Z0-9\-]+)',
            r'INV[:\s#]*([0-9]+)',
            r'invoice\s+number[:\s]+([A-Z0-9\-]+)',
            r'#\s*([0-9]{4,})',  # Invoice numbers are usually 4+ digits
            r'invoice[:\s]+([0-9]{6,})',  # Long numeric invoice numbers
        ]
        
        for pattern in patterns:
            match = re.search(pattern, body + body_preview + subject, re.IGNORECASE)
            if match:
                potential_number = match.group(1).strip()
                # Validate it's not just "number" or too short
                if len(potential_number) > 3 and potential_number.lower() != 'number':
                    invoice_number = potential_number
                    break
        
        if not invoice_number:
            # Use subject line or date as fallback identifier
            logger.warning(f"Could not extract invoice number from email: {subject}")
            # Create a unique ID from date and subject hash
            import hashlib
            date_str = received_date[:10] if received_date else datetime.now().strftime('%Y-%m-%d')
            subject_hash = hashlib.md5(subject.encode()).hexdigest()[:8]
            invoice_number = f"INV-{date_str}-{subject_hash}"
            logger.info(f"Using generated invoice number: {invoice_number}")
        
        # Extract amount (look for currency patterns like $1,234.56 or CAD 1,234.56)
        amount_patterns = [
            r'\$[\s]*([\d,]+\.?\d*)',
            r'CAD[\s]*([\d,]+\.?\d*)',
            r'amount[:\s]*\$?[\s]*([\d,]+\.?\d*)',
            r'total[:\s]*\$?[\s]*([\d,]+\.?\d*)'
        ]
        
        amount = None
        for pattern in amount_patterns:
            match = re.search(pattern, body + body_preview, re.IGNORECASE)
            if match:
                try:
                    amount = float(match.group(1).replace(',', ''))
                    break
                except ValueError:
                    continue
        
        # Extract billing date
        date_patterns = [
            r'billing[:\s]+date[:\s]+(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})',
            r'invoice[:\s]+date[:\s]+(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})',
            r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})'
        ]
        
        billing_date = None
        for pattern in date_patterns:
            match = re.search(pattern, body + body_preview, re.IGNORECASE)
            if match:
                try:
                    date_str = match.group(1)
                    # Try parsing different date formats
                    for fmt in ['%m/%d/%Y', '%m-%d-%Y', '%d/%m/%Y', '%Y-%m-%d']:
                        try:
                            billing_date = datetime.strptime(date_str, fmt).date()
                            break
                        except ValueError:
                            continue
                    if billing_date:
                        break
                except Exception:
                    continue
        
        # If no billing date found, use received date
        if not billing_date and received_date:
            try:
                billing_date = datetime.fromisoformat(received_date.replace('Z', '+00:00')).date()
            except Exception:
                pass
        
        return {
            'email_id': message.get('id'),
            'invoice_number': invoice_number,
            'amount': amount,
            'billing_date': billing_date,
            'received_date': received_date,
            'subject': subject
        }
    
    def get_invoice_line_items(self, invoice_number: str) -> List[Dict[str, Any]]:
        """Fetch line items for an invoice from Commerce/Billing API."""
        # Note: Commerce API requires partner center authentication
        # For now, we'll use a simplified approach that extracts from email or uses Graph API
        # In production, you may need to use Partner Center API or Azure Billing API
        
        token = self.auth_helper.get_graph_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        # Try to get invoice details from Graph API (if available)
        # This is a placeholder - actual implementation depends on available APIs
        logger.info(f"Fetching line items for invoice {invoice_number}")
        
        # For now, return empty list - will be populated from email parsing or manual mapping
        # In production, integrate with actual billing API
        return []
    
    def harvest_invoices(self, output_path: Optional[str] = None) -> pd.DataFrame:
        """Main method to harvest all invoices and create InvoiceLines dataframe."""
        if output_path is None:
            output_path = Path(self.config.get('local_data_path', './data')) / 'InvoiceLines.xlsx'
        else:
            output_path = Path(output_path)
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        logger.info("Starting invoice harvest...")
        invoices = self.get_invoice_emails()
        
        if not invoices:
            logger.warning("No invoices found")
            return pd.DataFrame()
        
        logger.info(f"Processing {len(invoices)} invoices")
        
        invoice_lines = []
        
        for invoice in invoices:
            invoice_number = invoice['invoice_number']
            billing_date = invoice['billing_date']
            total_amount = invoice.get('amount', 0)
            
            # Get line items (if available from API)
            line_items = self.get_invoice_line_items(invoice_number)
            
            if not line_items:
                # Create a placeholder line item with the total amount
                # In production, this should be replaced with actual line items from API
                invoice_lines.append({
                    'InvoiceNumber': invoice_number,
                    'LineId': '1',
                    'Service': 'Unknown',  # Will be mapped later
                    'SKU': 'Unknown',
                    'Quantity': 1,
                    'UnitPrice': total_amount,
                    'NetAmount': total_amount * 0.87 if total_amount else 0,  # Approximate (13% tax)
                    'TaxAmount': total_amount * 0.13 if total_amount else 0,
                    'TotalAmount': total_amount,
                    'BillingDate': billing_date,
                    'Currency': 'CAD',
                    'ServicePeriodStart': billing_date,
                    'ServicePeriodEnd': billing_date
                })
            else:
                # Process actual line items
                for idx, item in enumerate(line_items, 1):
                    invoice_lines.append({
                        'InvoiceNumber': invoice_number,
                        'LineId': str(idx),
                        'Service': item.get('service', 'Unknown'),
                        'SKU': item.get('sku', 'Unknown'),
                        'Quantity': item.get('quantity', 1),
                        'UnitPrice': item.get('unit_price', 0),
                        'NetAmount': item.get('net_amount', 0),
                        'TaxAmount': item.get('tax_amount', 0),
                        'TotalAmount': item.get('total_amount', 0),
                        'BillingDate': billing_date,
                        'Currency': item.get('currency', 'CAD'),
                        'ServicePeriodStart': item.get('period_start', billing_date),
                        'ServicePeriodEnd': item.get('period_end', billing_date)
                    })
        
        df = pd.DataFrame(invoice_lines)
        
        # Save to Excel
        df.to_excel(output_path, index=False, sheet_name='InvoiceLines')
        logger.info(f"Saved {len(df)} invoice lines to {output_path}")
        
        return df


def main():
    """Main entry point."""
    harvester = InvoiceHarvester()
    df = harvester.harvest_invoices()
    print(f"Harvested {len(df)} invoice lines")
    print(df.head())


if __name__ == "__main__":
    main()

