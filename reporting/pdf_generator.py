"""
Generate executive PDF report with cost summary, recommendations, and security risks.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from loguru import logger

from infra.config_loader import load_config


class PDFReportGenerator:
    """Generates executive PDF reports."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with configuration."""
        self.config = load_config(config_path)
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
        
    def _setup_custom_styles(self):
        """Setup custom paragraph styles."""
        # Only add styles if they don't already exist
        if 'CustomTitle' not in self.styles.byName:
            self.styles.add(ParagraphStyle(
                name='CustomTitle',
                parent=self.styles['Heading1'],
                fontSize=24,
                textColor=colors.HexColor('#1f4788'),
                spaceAfter=30,
                alignment=TA_CENTER
            ))
        
        if 'SectionHeader' not in self.styles.byName:
            self.styles.add(ParagraphStyle(
                name='SectionHeader',
                parent=self.styles['Heading2'],
                fontSize=16,
                textColor=colors.HexColor('#2e75b6'),
                spaceAfter=12,
                spaceBefore=12
            ))
        
        if 'BodyText' not in self.styles.byName:
            self.styles.add(ParagraphStyle(
                name='BodyText',
                parent=self.styles['Normal'],
                fontSize=10,
                spaceAfter=6
            ))
    
    def generate_report(self, data_dir: str, recommendations_dir: str, 
                       output_path: Optional[str] = None) -> str:
        """Generate complete executive PDF report."""
        if output_path is None:
            timestamp = datetime.now().strftime('%Y-%m')
            output_path = Path(self.config.get('local_output_path', './output')) / f'Monthly_Report_{timestamp}.pdf'
        else:
            output_path = Path(output_path)
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Create PDF document
        doc = SimpleDocTemplate(str(output_path), pagesize=letter,
                                rightMargin=72, leftMargin=72,
                                topMargin=72, bottomMargin=18)
        
        # Container for the 'Flowable' objects
        elements = []
        
        # Title
        title = Paragraph("Microsoft Cost Analytics Report", self.styles['CustomTitle'])
        elements.append(title)
        elements.append(Spacer(1, 0.2*inch))
        
        # Report date
        report_date = Paragraph(f"Report Date: {datetime.now().strftime('%B %d, %Y')}", 
                               self.styles['BodyText'])
        elements.append(report_date)
        elements.append(Spacer(1, 0.3*inch))
        
        # Executive Summary
        elements.append(Paragraph("Executive Summary", self.styles['SectionHeader']))
        summary_data = self._generate_summary(data_dir)
        elements.append(Paragraph(summary_data, self.styles['BodyText']))
        elements.append(Spacer(1, 0.2*inch))
        
        # Cost Breakdown
        elements.append(Paragraph("Cost Breakdown by Service", self.styles['SectionHeader']))
        cost_table = self._generate_cost_table(data_dir)
        if cost_table:
            elements.append(cost_table)
        elements.append(Spacer(1, 0.2*inch))
        
        # Top Recommendations
        elements.append(Paragraph("Top Cost Optimization Recommendations", self.styles['SectionHeader']))
        rec_table = self._generate_recommendations_table(recommendations_dir)
        if rec_table:
            elements.append(rec_table)
        elements.append(Spacer(1, 0.2*inch))
        
        # Security Risks
        elements.append(Paragraph("Security & Compliance Risks", self.styles['SectionHeader']))
        risks_table = self._generate_risks_table(recommendations_dir)
        if risks_table:
            elements.append(risks_table)
        elements.append(Spacer(1, 0.2*inch))
        
        # Build PDF
        doc.build(elements)
        
        logger.info(f"PDF report generated: {output_path}")
        return str(output_path)
    
    def _generate_summary(self, data_dir: str) -> str:
        """Generate executive summary text."""
        data_path = Path(data_dir)
        
        summary_parts = []
        
        # Total cost
        invoice_df = pd.read_excel(data_path / 'InvoiceLines.xlsx') if (data_path / 'InvoiceLines.xlsx').exists() else pd.DataFrame()
        azure_df = pd.read_excel(data_path / 'AzureUsage.xlsx') if (data_path / 'AzureUsage.xlsx').exists() else pd.DataFrame()
        
        invoice_total = invoice_df['TotalAmount'].sum() if not invoice_df.empty else 0
        azure_total = azure_df['PreTaxCost'].sum() * 30 if not azure_df.empty else 0  # Monthly estimate
        total_cost = invoice_total + azure_total
        
        summary_parts.append(f"<b>Total Monthly Cost:</b> ${total_cost:,.2f} CAD")
        summary_parts.append(f"<b>Invoice Costs:</b> ${invoice_total:,.2f} CAD")
        summary_parts.append(f"<b>Azure Costs:</b> ${azure_total:,.2f} CAD")
        
        # License count
        licenses_df = pd.read_excel(data_path / 'Licenses.xlsx') if (data_path / 'Licenses.xlsx').exists() else pd.DataFrame()
        if not licenses_df.empty:
            total_licenses = licenses_df['UserPrincipalName'].nunique()
            summary_parts.append(f"<b>Total Licensed Users:</b> {total_licenses}")
        
        return "<br/>".join(summary_parts)
    
    def _generate_cost_table(self, data_dir: str) -> Optional[Table]:
        """Generate cost breakdown table."""
        data_path = Path(data_dir)
        
        invoice_df = pd.read_excel(data_path / 'InvoiceLines.xlsx') if (data_path / 'InvoiceLines.xlsx').exists() else pd.DataFrame()
        
        if invoice_df.empty:
            return None
        
        # Group by service
        service_costs = invoice_df.groupby('Service')['TotalAmount'].sum().reset_index()
        service_costs = service_costs.sort_values('TotalAmount', ascending=False)
        
        # Prepare table data
        data = [['Service', 'Total Cost (CAD)']]
        for _, row in service_costs.iterrows():
            data.append([row['Service'], f"${row['TotalAmount']:,.2f}"])
        
        # Create table
        table = Table(data, colWidths=[4*inch, 2*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        return table
    
    def _generate_recommendations_table(self, recommendations_dir: str) -> Optional[Table]:
        """Generate top recommendations table."""
        rec_path = Path(recommendations_dir)
        
        m365_file = rec_path / 'M365_Recommendations.xlsx'
        azure_file = rec_path / 'Azure_Recommendations.xlsx'
        
        all_recs = []
        
        if m365_file.exists():
            df = pd.read_excel(m365_file)
            if not df.empty and 'AnnualizedSavings' in df.columns:
                top_m365 = df.nlargest(5, 'AnnualizedSavings')
                for _, row in top_m365.iterrows():
                    all_recs.append({
                        'Type': 'M365',
                        'Description': f"{row.get('UserPrincipalName', 'N/A')} - {row.get('RecommendationType', 'Optimization')}",
                        'Savings': row.get('AnnualizedSavings', 0)
                    })
        
        if azure_file.exists():
            df = pd.read_excel(azure_file)
            if not df.empty and 'AnnualizedSavings' in df.columns:
                top_azure = df.nlargest(5, 'AnnualizedSavings')
                for _, row in top_azure.iterrows():
                    all_recs.append({
                        'Type': 'Azure',
                        'Description': f"{row.get('ResourceId', 'N/A')[:50]} - {row.get('RecommendationType', 'Optimization')}",
                        'Savings': row.get('AnnualizedSavings', 0)
                    })
        
        if not all_recs:
            return None
        
        # Sort by savings and take top 10
        all_recs.sort(key=lambda x: x['Savings'], reverse=True)
        top_recs = all_recs[:10]
        
        # Prepare table data
        data = [['Type', 'Recommendation', 'Annual Savings (CAD)']]
        for rec in top_recs:
            data.append([
                rec['Type'],
                rec['Description'][:60] + '...' if len(rec['Description']) > 60 else rec['Description'],
                f"${rec['Savings']:,.2f}"
            ])
        
        table = Table(data, colWidths=[1*inch, 4*inch, 1.5*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (2, 0), (2, -1), 'RIGHT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 1), (-1, -1), 9)
        ]))
        
        return table
    
    def _generate_risks_table(self, recommendations_dir: str) -> Optional[Table]:
        """Generate security risks table."""
        rec_path = Path(recommendations_dir)
        risks_file = rec_path / 'Security_Risks.xlsx'
        
        if not risks_file.exists():
            return None
        
        df = pd.read_excel(risks_file)
        if df.empty:
            return None
        
        # Prepare table data
        data = [['Severity', 'Risk', 'Mitigation']]
        for _, row in df.head(10).iterrows():  # Top 10 risks
            data.append([
                row.get('Severity', 'Unknown'),
                row.get('Title', 'N/A')[:50],
                row.get('Mitigation', 'N/A')[:80] + '...' if len(str(row.get('Mitigation', ''))) > 80 else str(row.get('Mitigation', 'N/A'))
            ])
        
        table = Table(data, colWidths=[1*inch, 2.5*inch, 3*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 1), (-1, -1), 9)
        ]))
        
        return table


def main():
    """Main entry point."""
    generator = PDFReportGenerator()
    pdf_path = generator.generate_report('./data', './output')
    print(f"PDF report generated: {pdf_path}")


if __name__ == "__main__":
    main()

