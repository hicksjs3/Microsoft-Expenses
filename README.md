# Microsoft Cost Analytics & Optimization System

Automated assistant and dashboard that aggregates monthly costs across Microsoft estate (Azure + Microsoft 365 + Teams telephony), correlates cost with usage, generates optimization recommendations, flags security risks, and publishes executive PDF reports monthly.

## Features

- **Data Ingestion**: Automatically harvests invoices from Outlook, collects M365 usage reports, exports Azure costs, and captures Teams call records
- **Cost Analysis**: Aggregates costs by service, SKU, and month with reconciliation validation
- **Optimization Recommendations**: 
  - M365 license optimization (inactive accounts, E5 downgrades, add-on audits)
  - Azure cost optimization (rightsizing, schedules, commitments, storage lifecycle)
- **Security & Compliance**: MFA enforcement tracking, data residency checks, governance tagging
- **Anomaly Detection**: Identifies cost spikes and unusual consumption patterns
- **Reporting**: Generates executive PDF reports and Teams notifications
- **Data Residency**: All data stored in Canadian SharePoint locations

## Prerequisites

- Python 3.9 or higher
- Microsoft 365 admin account (jhicks.admin@sensortechcanada.com)
- Azure subscription access (for Azure cost data)
- SharePoint site with document library access
- Microsoft Graph API permissions (Reports.Read.All, CallRecords.Read.All, Directory.Read.All)

## Installation

1. **Clone or download this repository**

2. **Create a virtual environment** (recommended):
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies**:
```bash
pip install -r infra/requirements.txt
```

4. **Configure the system**:
   - Edit `infra/config.yaml` with your settings:
     - Tenant ID
     - SharePoint site URL
     - Azure subscription IDs
     - Budget thresholds
     - MFA enforcement date
     - Teams webhook URL (optional)

5. **Set up authentication**:
   - The system uses interactive authentication for Microsoft Graph and Azure APIs
   - On first run, you'll be prompted to authenticate via browser
   - Credentials are cached for subsequent runs

## Usage

### Quick Start (Copy & Paste Ready)

**Start the application:**
```bash
cd "/Users/jshicks3/Microsoft Expenses" && ./start.sh
```

**Run full refresh:**
```bash
cd "/Users/jshicks3/Microsoft Expenses" && ./run-refresh.sh
```

**Test connection:**
```bash
cd "/Users/jshicks3/Microsoft Expenses" && ./test-connection.sh
```

### User Interface (Recommended)

The easiest way to use the system is through the web-based interface:

```bash
./start.sh
```

**A new Comet browser window will automatically open** where you can:
- Run full data refresh with a single click
- Test SharePoint connection
- View configuration and data files
- Monitor refresh progress

**Alternative: Command Line Menu**

For a simple text-based interface:

```bash
python3 scripts/cli_menu.py
```

### Full Data Refresh (Direct)

Run the complete data refresh pipeline directly:

```bash
python3 scripts/run_full_refresh.py
```

This will:
1. Harvest invoices from Outlook
2. Collect M365 usage reports (Email, Teams, SharePoint, OneDrive)
3. Export Azure cost data
4. Collect Teams call records
5. Normalize all data
6. Validate and reconcile totals
7. Generate optimization recommendations
8. Create security risk register
9. Detect anomalies
10. Generate PDF report
11. Upload to SharePoint
12. Send Teams notifications (if configured)

### Individual Components

You can also run individual components:

**Harvest Invoices**:
```bash
python data-ingestion/invoice_harvest.py
```

**Collect M365 Usage**:
```bash
python data-ingestion/graph_usage_collector.py
```

**Export Azure Costs**:
```bash
python data-ingestion/azure_cost_export.py
```

**Generate Recommendations**:
```bash
python recommendations/m365_optimization.py
python recommendations/azure_optimization.py
```

**Generate PDF Report**:
```bash
python reporting/pdf_generator.py
```

## Configuration

Edit `infra/config.yaml` to configure:

- **Microsoft 365 / Entra ID**: Tenant ID, admin email
- **SharePoint**: Site URL, library name, folder structure
- **Azure**: Subscription IDs, Canadian region preferences
- **Data Collection**: Lookback days, invoice email filters
- **Budget & Alerts**: Thresholds, monthly budgets by service
- **Security**: MFA enforcement date, data residency requirements
- **Recommendation Rules**: Inactivity thresholds, E5 analysis period, anomaly detection thresholds

## Data Files

The system generates the following Excel files:

### Data Files (in `./data/`):
- `InvoiceLines.xlsx` - Invoice line items
- `AzureUsage.xlsx` - Azure cost usage details
- `EmailUsage.xlsx` - Email activity reports
- `TeamsUsage.xlsx` - Teams activity reports
- `SharePointUsage.xlsx` - SharePoint usage
- `OneDriveUsage.xlsx` - OneDrive usage
- `PSTNCallRecords.xlsx` - Teams PSTN call records
- `Licenses.xlsx` - License inventory

### Recommendation Files (in `./output/recommendations/`):
- `M365_Recommendations.xlsx` - M365 optimization recommendations
- `Azure_Recommendations.xlsx` - Azure optimization recommendations
- `Security_Risks.xlsx` - Security and compliance risks
- `Anomalies.xlsx` - Cost anomaly detection results

### Reports (in `./output/`):
- `Monthly_Report_YYYY-MM.pdf` - Executive PDF report
- `validation_report.txt` - Data validation results

## Power BI Integration

1. **Import Data**:
   - Open Power BI Desktop
   - Import all Excel files from the `data/` directory
   - Create relationships between tables
   - Add a Calendar table for time intelligence

2. **Add Measures**:
   - Copy measures from `powerbi/measures.dax`
   - Paste into Power BI and create measures

3. **Workload Mapping**:
   - Import `powerbi/workload_map.csv`
   - Use for SKU to workload mapping

4. **Refresh Data**:
   - Set up scheduled refresh or refresh manually
   - Data source paths should point to SharePoint or local files

## Scheduling

### Windows Task Scheduler

Create a scheduled task to run monthly:

1. Open Task Scheduler
2. Create Basic Task
3. Set trigger: Monthly, first day of month
4. Action: Start a program
5. Program: `python`
6. Arguments: `scripts/run_full_refresh.py`
7. Start in: Path to project directory

### Linux/Mac Cron

Add to crontab:
```bash
0 0 1 * * cd /path/to/project && /path/to/venv/bin/python scripts/run_full_refresh.py
```

## Testing

Run tests to verify functionality:

```bash
pytest tests/
```

Individual test files:
- `test_reconciliation.py` - Tests data validation and reconciliation
- `test_rules.py` - Tests recommendation logic
- `test_data_ingestion.py` - Tests data normalization

## Security Considerations

- **Authentication**: Uses delegated authentication with admin account
- **Credentials**: Never commit secrets to repository (use `.gitignore`)
- **Data Residency**: All data stored in Canadian SharePoint regions
- **MFA**: System checks MFA enforcement status before Azure operations
- **Least Privilege**: Uses minimal Graph API scopes required
- **Audit Logging**: All operations logged for audit trail

## Troubleshooting

### Authentication Errors
- Ensure you're using the correct admin account
- Check that required Graph API permissions are granted
- Clear token cache and re-authenticate

### SharePoint Upload Failures
- Verify SharePoint site URL is correct
- Check that account has write permissions to document library
- Ensure folder paths exist or are created automatically

### Azure Cost Export Issues
- Verify Azure subscription IDs are correct
- Check that account has Cost Management Reader role
- Ensure Canadian region filtering is configured if required

### Missing Data
- Check that invoice emails are in Outlook inbox
- Verify Graph API reports are enabled in tenant
- Ensure Azure Cost Management exports are configured

## Project Structure

```
.
├── infra/                  # Configuration and infrastructure
│   ├── config.yaml        # Main configuration file
│   ├── requirements.txt   # Python dependencies
│   ├── auth_helper.py     # Authentication utilities
│   └── config_loader.py   # Configuration loader
├── data-ingestion/        # Data collection scripts
│   ├── invoice_harvest.py
│   ├── graph_usage_collector.py
│   ├── azure_cost_export.py
│   ├── teams_call_records.py
│   └── data_normalizer.py
├── storage/              # Storage and validation
│   ├── upload_to_sharepoint.py
│   └── data_validator.py
├── powerbi/              # Power BI assets
│   ├── measures.dax
│   └── workload_map.csv
├── recommendations/       # Recommendation engines
│   ├── m365_optimization.py
│   ├── azure_optimization.py
│   ├── security_risk_register.py
│   └── anomaly_detection.py
├── reporting/            # Reporting components
│   ├── pdf_generator.py
│   └── teams_notifier.py
├── scripts/              # Orchestration scripts
│   └── run_full_refresh.py
├── tests/                # Test files
│   ├── test_reconciliation.py
│   ├── test_rules.py
│   └── test_data_ingestion.py
├── data/                 # Generated data files (gitignored)
├── output/               # Generated reports (gitignored)
└── README.md             # This file
```

## Support

For issues or questions:
1. Check the troubleshooting section
2. Review validation reports in `output/validation_report.txt`
3. Check logs for detailed error messages

## License

This project is for internal use by SensorTech Canada.

## Version History

- **v1.0** - Initial implementation
  - Invoice harvesting
  - M365 usage collection
  - Azure cost export
  - Recommendation engines
  - PDF reporting
  - SharePoint integration

