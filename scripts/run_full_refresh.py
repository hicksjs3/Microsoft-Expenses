"""
Main orchestration script for complete data refresh.
Runs all data collection, normalization, validation, recommendations, and reporting.
"""

import sys
import warnings

# Suppress urllib3 OpenSSL warning BEFORE any imports (harmless compatibility warning)
warnings.filterwarnings('ignore', message='.*urllib3.*OpenSSL.*')
warnings.filterwarnings('ignore', category=UserWarning, module='urllib3')

from pathlib import Path
from datetime import datetime
import pandas as pd
from loguru import logger

# Also disable urllib3 warnings after import
try:
    import urllib3
    urllib3.disable_warnings()
except:
    pass

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import importlib.util

def load_module(file_path):
    """Load a Python module from a file path."""
    file_path = Path(file_path)
    module_name = file_path.stem.replace('-', '_')
    spec = importlib.util.spec_from_file_location(module_name, str(file_path))
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module from {file_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

base_path = Path(__file__).parent.parent

# Import all modules
_config_loader = load_module(base_path / 'infra' / 'config_loader.py')
load_config = _config_loader.load_config

_invoice_harvest = load_module(base_path / 'data-ingestion' / 'invoice_harvest.py')
InvoiceHarvester = _invoice_harvest.InvoiceHarvester

_graph_usage = load_module(base_path / 'data-ingestion' / 'graph_usage_collector.py')
GraphUsageCollector = _graph_usage.GraphUsageCollector

_teams_calls = load_module(base_path / 'data-ingestion' / 'teams_call_records.py')
TeamsCallRecordsCollector = _teams_calls.TeamsCallRecordsCollector

_azure_cost = load_module(base_path / 'data-ingestion' / 'azure_cost_export.py')
AzureCostExporter = _azure_cost.AzureCostExporter

_data_norm = load_module(base_path / 'data-ingestion' / 'data_normalizer.py')
DataNormalizer = _data_norm.DataNormalizer

_data_valid = load_module(base_path / 'storage' / 'data_validator.py')
DataValidator = _data_valid.DataValidator

_sharepoint = load_module(base_path / 'storage' / 'upload_to_sharepoint.py')
SharePointUploader = _sharepoint.SharePointUploader

_m365_opt = load_module(base_path / 'recommendations' / 'm365_optimization.py')
M365Optimizer = _m365_opt.M365Optimizer

_azure_opt = load_module(base_path / 'recommendations' / 'azure_optimization.py')
AzureOptimizer = _azure_opt.AzureOptimizer

_security = load_module(base_path / 'recommendations' / 'security_risk_register.py')
SecurityRiskRegister = _security.SecurityRiskRegister

_anomaly = load_module(base_path / 'recommendations' / 'anomaly_detection.py')
AnomalyDetector = _anomaly.AnomalyDetector

_pdf_gen = load_module(base_path / 'reporting' / 'pdf_generator.py')
PDFReportGenerator = _pdf_gen.PDFReportGenerator

_teams_notif = load_module(base_path / 'reporting' / 'teams_notifier.py')
TeamsNotifier = _teams_notif.TeamsNotifier

_exec_summary = load_module(base_path / 'reporting' / 'executive_summary.py')
ExecutiveSummaryGenerator = _exec_summary.ExecutiveSummaryGenerator


def run_full_refresh(config_path: str = None):
    """Run complete data refresh pipeline."""
    start_time = datetime.now()
    logger.info("=" * 60)
    logger.info("Starting Full Data Refresh")
    logger.info("=" * 60)
    
    # Load configuration
    config = load_config(config_path)
    data_dir = Path(config.get('local_data_path', './data'))
    output_dir = Path(config.get('local_output_path', './output'))
    recommendations_dir = output_dir / 'recommendations'
    
    # Create directories
    data_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    recommendations_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        # Step 1: Harvest invoices
        logger.info("Step 1/10: Harvesting invoices...")
        invoice_df = pd.DataFrame()
        invoice_emails = []
        try:
            invoice_harvester = InvoiceHarvester(config_path)
            invoice_emails = invoice_harvester.get_invoice_emails()
            if invoice_emails:
                invoice_df = invoice_harvester.harvest_invoices(str(data_dir / 'InvoiceLines.xlsx'))
                logger.info(f"Harvested {len(invoice_df)} invoice lines")
            else:
                logger.warning("No invoice emails found. This may be normal if:")
                logger.warning("  - No invoice emails exist in mailbox")
                logger.warning("  - Mail.Read permission not granted")
                logger.warning("  - Emails are in a different folder")
                logger.warning("Continuing with other data sources...")
        except Exception as e:
            logger.error(f"Invoice harvest failed: {e}")
            logger.warning("Continuing with other data sources. Invoice data will be skipped.")
            logger.warning("To fix: Ensure Mail.Read permission is granted and invoice emails exist.")
        
        # Step 2: Collect M365 usage
        logger.info("Step 2/10: Collecting M365 usage data...")
        usage_collector = GraphUsageCollector(config_path)
        usage_results = usage_collector.collect_all_usage(str(data_dir))
        logger.info(f"Collected usage data for {len(usage_results)} services")
        
        # Step 3: Collect Teams call records
        logger.info("Step 3/10: Collecting Teams call records...")
        call_collector = TeamsCallRecordsCollector(config_path)
        call_records_df = call_collector.collect_call_records(
            output_path=str(data_dir / 'PSTNCallRecords.xlsx')
        )
        logger.info(f"Collected {len(call_records_df)} call records")
        
        # Step 4: Export Azure costs
        logger.info("Step 4/10: Exporting Azure cost data...")
        azure_exporter = AzureCostExporter(config_path)
        azure_df = azure_exporter.export_all_subscriptions(str(data_dir / 'AzureUsage.xlsx'))
        logger.info(f"Exported {len(azure_df)} Azure usage records")
        
        # Step 5: Normalize all data
        logger.info("Step 5/10: Normalizing data...")
        normalizer = DataNormalizer(config_path)
        normalized_data = normalizer.normalize_all(str(data_dir), str(data_dir))
        logger.info(f"Normalized {len(normalized_data)} data files")
        
        # Step 6: Validate and reconcile
        logger.info("Step 6/10: Validating data...")
        validator = DataValidator(config_path)
        validation_results = validator.validate_all(str(data_dir), invoice_emails if invoice_emails else None)
        validator.generate_validation_report(
            validation_results,
            str(output_dir / 'validation_report.txt')
        )
        
        if not validation_results['overall_passed']:
            logger.warning("Data validation found errors. Review validation_report.txt")
            # Don't fail - continue with what we have
        else:
            logger.info("Data validation passed")
        
        # Step 7: Generate recommendations
        logger.info("Step 7/10: Generating recommendations...")
        
        # M365 recommendations
        m365_optimizer = M365Optimizer(config_path)
        m365_recs = m365_optimizer.generate_all_recommendations(
            str(data_dir),
            str(recommendations_dir / 'M365_Recommendations.xlsx')
        )
        logger.info(f"Generated {len(m365_recs)} M365 recommendations")
        
        # Azure recommendations
        azure_optimizer = AzureOptimizer(config_path)
        azure_recs = azure_optimizer.generate_all_recommendations(
            str(data_dir),
            str(recommendations_dir / 'Azure_Recommendations.xlsx')
        )
        logger.info(f"Generated {len(azure_recs)} Azure recommendations")
        
        # Security risks
        security_register = SecurityRiskRegister(config_path)
        security_risks = security_register.generate_all_risks(
            str(data_dir),
            str(recommendations_dir / 'M365_Recommendations.xlsx'),
            str(recommendations_dir / 'Security_Risks.xlsx')
        )
        logger.info(f"Identified {len(security_risks)} security risks")
        
        # Anomalies
        anomaly_detector = AnomalyDetector(config_path)
        anomalies = anomaly_detector.generate_all_anomalies(
            str(data_dir),
            str(recommendations_dir / 'Anomalies.xlsx')
        )
        logger.info(f"Detected {len(anomalies)} anomalies")
        
        # Step 8: Generate executive summary with validation
        logger.info("Step 8/10: Generating executive summary...")
        exec_summary_gen = ExecutiveSummaryGenerator(config_path)
        exec_summary_path = exec_summary_gen.generate_actionable_summary(
            str(data_dir),
            str(recommendations_dir)
        )
        logger.info(f"Executive summary generated: {exec_summary_path}")
        
        # Step 9: Generate PDF report
        logger.info("Step 9/10: Generating PDF report...")
        pdf_generator = PDFReportGenerator(config_path)
        pdf_path = pdf_generator.generate_report(
            str(data_dir),
            str(recommendations_dir)
        )
        logger.info(f"PDF report generated: {pdf_path}")
        
        # Step 10: Upload to SharePoint
        logger.info("Step 10/10: Uploading to SharePoint...")
        sharepoint_uploader = SharePointUploader(config_path)
        
        # Upload data files
        upload_results = sharepoint_uploader.upload_data_files(str(data_dir))
        logger.info(f"Uploaded {sum(upload_results.values())} data files")
        
        # Upload recommendations
        rec_upload_results = sharepoint_uploader.upload_recommendations(str(recommendations_dir))
        logger.info(f"Uploaded {sum(rec_upload_results.values())} recommendation files")
        
        # Upload PDF report
        if Path(pdf_path).exists():
            sharepoint_uploader.upload_report(pdf_path)
            logger.info("PDF report uploaded to SharePoint")
        
        # Step 10: Send Teams notifications (if configured)
        teams_notifier = TeamsNotifier(config_path)
        if teams_notifier.webhook_url:
            logger.info("Sending Teams notifications...")
            teams_notifier.send_cost_summary(str(data_dir), pdf_path)
            alerts = teams_notifier.check_and_send_alerts(str(data_dir))
            logger.info(f"Sent {sum(alerts.values())} Teams notifications")
        
        # Summary
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        logger.info("=" * 60)
        logger.info("Full Data Refresh Completed Successfully")
        logger.info(f"Duration: {duration:.2f} seconds")
        logger.info("=" * 60)
        
        return {
            'success': True,
            'duration_seconds': duration,
            'invoice_lines': len(invoice_df) if not invoice_df.empty else 0,
            'azure_records': len(azure_df) if not azure_df.empty else 0,
            'm365_recommendations': len(m365_recs) if not m365_recs.empty else 0,
            'azure_recommendations': len(azure_recs) if not azure_recs.empty else 0,
            'security_risks': len(security_risks) if not security_risks.empty else 0,
            'anomalies': len(anomalies) if not anomalies.empty else 0,
            'pdf_path': pdf_path,
            'executive_summary_path': exec_summary_path,
            'warnings': 'Invoice data may be incomplete - check validation report' if invoice_df.empty else None
        }
        
    except Exception as e:
        logger.error(f"Error during full refresh: {e}")
        logger.exception(e)
        return {
            'success': False,
            'error': str(e)
        }


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Run full data refresh')
    parser.add_argument('--config', type=str, help='Path to config file')
    args = parser.parse_args()
    
    result = run_full_refresh(args.config)
    
    if result['success']:
        print("\n✓ Refresh completed successfully")
        print(f"  - Invoice lines: {result.get('invoice_lines', 0)}")
        print(f"  - Azure records: {result.get('azure_records', 0)}")
        print(f"  - M365 recommendations: {result.get('m365_recommendations', 0)}")
        print(f"  - Azure recommendations: {result.get('azure_recommendations', 0)}")
        print(f"  - Security risks: {result.get('security_risks', 0)}")
        print(f"  - Anomalies: {result.get('anomalies', 0)}")
        print(f"  - PDF report: {result.get('pdf_path', 'N/A')}")
    else:
        print(f"\n✗ Refresh failed: {result.get('error', 'Unknown error')}")
        sys.exit(1)


if __name__ == "__main__":
    main()

