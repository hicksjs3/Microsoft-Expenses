# DEMONSTRATION GUIDE
## Microsoft Cost Analytics System

---

## Quick Start (5 Minutes)

### Step 1: Launch the Interface

```bash
cd "/Users/jshicks3/Microsoft Expenses"
./start_app.sh
```

**Select Option 1** for Web Interface

The browser will open automatically at: `http://localhost:8501`

---

## Web Interface Walkthrough

### 🏠 Home Screen

You'll see 4 tabs:
1. **🚀 Run Refresh** - Execute data pipeline
2. **📈 View Data** - Browse generated files
3. **⚙️ Settings** - View configuration
4. **ℹ️ About** - System information

---

### Tab 1: Run Refresh

#### Test Connection First (Recommended)

1. Click **🧪 Test Connection** button
2. Browser will open for authentication
3. Sign in with: `jhicks.admin@sensortechcanada.com`
4. Grant requested permissions
5. See test results:
   - ✓ Configuration loaded
   - ✓ Authentication successful
   - ✓ SharePoint connected

#### Run Full Data Refresh

1. Click **🔄 Start Full Refresh** button
2. Watch progress bar and status messages
3. Pipeline executes (5-10 minutes):
   ```
   Step 1/9: Harvesting invoices...
   Step 2/9: Collecting M365 usage...
   Step 3/9: Collecting Teams calls...
   Step 4/9: Exporting Azure costs...
   Step 5/9: Normalizing data...
   Step 6/9: Validating data...
   Step 7/9: Generating recommendations...
   Step 8/9: Generating PDF...
   Step 9/9: Uploading to SharePoint...
   ```

4. View results:
   - Invoice Lines: X rows
   - Azure Records: X rows
   - M365 Recommendations: X items
   - Azure Recommendations: X items
   - Security Risks: X items
   - Anomalies: X detected

---

### Tab 2: View Data

Browse generated files organized by type:

**📁 Data Files** (left column)
```
📄 InvoiceLines.xlsx
   Size: XX KB | Modified: 2025-11-29 14:30

📄 AzureUsage.xlsx
   Size: XX KB | Modified: 2025-11-29 14:35

📄 EmailUsage.xlsx
   Size: XX KB | Modified: 2025-11-29 14:32

📄 TeamsUsage.xlsx
   Size: XX KB | Modified: 2025-11-29 14:33

📄 Licenses.xlsx
   Size: XX KB | Modified: 2025-11-29 14:34
```

**📊 Reports & Recommendations** (right column)
```
📄 M365_Recommendations.xlsx
   Size: XX KB | Modified: 2025-11-29 14:40

📄 Azure_Recommendations.xlsx
   Size: XX KB | Modified: 2025-11-29 14:41

📄 Security_Risks.xlsx
   Size: XX KB | Modified: 2025-11-29 14:42

📄 Monthly_Report_2025-11.pdf
   Size: XX KB | Modified: 2025-11-29 14:45
```

---

### Tab 3: Settings

View current configuration:

```json
{
  "Tenant ID": "989cdbcd-474f-44c3-98e4-6cdfc81c901c",
  "SharePoint Site": "https://sensortechca.sharepoint.com/sites/MicrosoftCostReview",
  "Admin Email": "jhicks.admin@sensortechcanada.com",
  "Lookback Days": 90,
  "Budget Threshold": "80%",
  "Canadian Storage Only": true
}
```

To modify settings: Edit `infra/config.yaml`

---

### Tab 4: About

System information and feature overview

---

## Alternative: CLI Menu

For terminal-only access:

```bash
python3 scripts/cli_menu.py
```

**Menu Options:**
```
Main Menu:
  1. Run Full Data Refresh
  2. Test SharePoint Connection
  3. View Configuration
  4. View Data Files
  5. Exit
```

Same functionality, text-based interface.

---

## Expected Output Files

### Data Directory (`./data/`)
- `InvoiceLines.xlsx` - Invoice line items with costs
- `AzureUsage.xlsx` - Azure resource usage and costs
- `EmailUsage.xlsx` - Email activity by user
- `TeamsUsage.xlsx` - Teams activity by user
- `SharePointUsage.xlsx` - SharePoint site usage
- `OneDriveUsage.xlsx` - OneDrive storage by user
- `PSTNCallRecords.xlsx` - Teams telephony calls
- `Licenses.xlsx` - Assigned licenses by user

### Output Directory (`./output/`)
- `validation_report.txt` - Data quality report
- `recommendations/M365_Recommendations.xlsx` - License optimization
- `recommendations/Azure_Recommendations.xlsx` - Cloud optimization
- `recommendations/Security_Risks.xlsx` - Compliance issues
- `recommendations/Anomalies.xlsx` - Cost spikes
- `Monthly_Report_YYYY-MM.pdf` - Executive summary

### SharePoint (Automatically Uploaded)
```
/Data/
  ├── Invoices/
  │   └── InvoiceLines.xlsx
  ├── Usage/
  │   ├── EmailUsage.xlsx
  │   ├── TeamsUsage.xlsx
  │   ├── SharePointUsage.xlsx
  │   ├── OneDriveUsage.xlsx
  │   ├── PSTNCallRecords.xlsx
  │   └── Licenses.xlsx
  ├── Azure/
  │   └── AzureUsage.xlsx
  └── Recommendations/
      ├── M365_Recommendations.xlsx
      ├── Azure_Recommendations.xlsx
      ├── Security_Risks.xlsx
      └── Anomalies.xlsx
/Reports/
  └── Monthly_Report_2025-11.pdf
```

---

## Sample Report Contents

### M365 Recommendations
| User | Current SKU | Proposed SKU | Annual Savings | Risk | Action |
|------|-------------|--------------|----------------|------|--------|
| inactive.user@company.com | E3 | Remove | $432/year | Low | No activity 90+ days |
| power.user@company.com | E5 | E3 + Add-ons | $252/year | Medium | E5 features unused |

### Azure Recommendations
| Resource | Type | Current Cost | Proposed Action | Monthly Savings |
|----------|------|--------------|-----------------|-----------------|
| vm-prod-001 | Virtual Machine | $300/mo | Rightsize to D2s | $90/mo |
| storage-dev | Blob Storage | $150/mo | Lifecycle to Cool | $75/mo |

### Security Risks
| Risk | Severity | Description | Mitigation |
|------|----------|-------------|------------|
| MFA Not Enforced | High | MFA required by Dec 2025 | Enable MFA for all admins |
| Untagged Resources | Medium | 15 resources lack tags | Apply tagging policy |

---

## Power BI Integration

### Import Data

1. Open Power BI Desktop
2. **Get Data** → Excel
3. Navigate to `./data/` folder
4. Select all `.xlsx` files
5. Click **Load**

### Create Relationships

1. Go to **Model** view
2. Link tables:
   - `InvoiceLines[BillingDate]` → `Calendar[Date]`
   - `Licenses[UserPrincipalName]` → `EmailUsage[UserPrincipalName]`
   - `Licenses[UserPrincipalName]` → `TeamsUsage[UserPrincipalName]`

### Add DAX Measures

1. Open `powerbi/measures.dax`
2. Copy measures one by one
3. In Power BI: **Home** → **New Measure**
4. Paste DAX code
5. Repeat for all measures

### Create Visualizations

**Page 1: Cost Overview**
- Card: Total Cost
- Line Chart: Monthly Cost
- Bar Chart: Cost by Service
- Table: Top 10 Resources

**Page 2: Recommendations**
- Table: M365 Recommendations (sorted by savings)
- Table: Azure Recommendations (sorted by savings)
- Card: Total Potential Savings

**Page 3: Security**
- Table: Security Risks (colored by severity)
- Gauge: Tag Coverage %
- Card: MFA Status

**Page 4: Usage**
- Scatter: Usage vs Cost (value score)
- Bar: Active vs Inactive Users
- Line: Usage Trends

---

## Scheduling for Production

### Monthly Execution (Recommended)

**macOS/Linux (cron)**
```bash
# Edit crontab
crontab -e

# Add line (runs 1st day of month at 8am)
0 8 1 * * cd "/Users/jshicks3/Microsoft Expenses" && /usr/bin/python3 scripts/run_full_refresh.py >> /tmp/cost-analytics.log 2>&1
```

**Windows (Task Scheduler)**
1. Open Task Scheduler
2. Create Basic Task
3. Name: "Microsoft Cost Analytics"
4. Trigger: Monthly, Day 1, 8:00 AM
5. Action: Start a program
6. Program: `python3`
7. Arguments: `scripts/run_full_refresh.py`
8. Start in: `/Users/jshicks3/Microsoft Expenses`

---

## Troubleshooting Demo

### Test 1: Authentication
```bash
python3 scripts/test_sharepoint.py
```
Expected: All tests pass ✓

### Test 2: Configuration
```bash
python3 -c "from infra.config_loader import load_config; import json; print(json.dumps(load_config(), indent=2))"
```
Expected: JSON output with your settings

### Test 3: Individual Components
```bash
# Test invoice harvest (will prompt for auth)
python3 data-ingestion/invoice_harvest.py

# Test usage collection
python3 data-ingestion/graph_usage_collector.py

# Test recommendations
python3 recommendations/m365_optimization.py ./data
```

---

## Video Demo Script

### Opening (30 seconds)
"Welcome to the Microsoft Cost Analytics System. This tool automatically analyzes your Microsoft 365 and Azure costs, identifies optimization opportunities, and generates executive reports."

### Configuration (1 minute)
"First, we've configured the system with your tenant ID and SharePoint site. All data will be stored in Canadian regions for compliance."

### Connection Test (1 minute)
"Let's test the connection. Click Test Connection... authenticate in the browser... and we see all tests pass - configuration, authentication, and SharePoint access confirmed."

### Full Refresh (3 minutes)
"Now we'll run a full data refresh. Click Start Full Refresh... the system is now collecting data from Outlook, Microsoft Graph, and Azure. Progress is shown in real-time..."

"After 5 minutes, the refresh completes. We see metrics: invoice lines collected, Azure records analyzed, and recommendations generated."

### View Results (2 minutes)
"Switch to View Data tab. Here are all the Excel files generated - invoices, usage data, and recommendations. On the right, we have our analysis reports and the executive PDF."

### Recommendations (1 minute)
"Looking at M365 Recommendations, we identify inactive accounts that could be removed, saving $432 per year. Azure Recommendations suggests rightsizing VMs for $90/month savings."

### Power BI (1 minute)
"Import these Excel files into Power BI, apply the included DAX measures, and you have an interactive dashboard with drill-down capabilities."

### Closing (30 seconds)
"Schedule this to run monthly, and you'll have automated cost intelligence for your entire Microsoft estate. Thank you!"

---

## Next Steps After Demo

1. **First Run**
   - Execute full refresh
   - Review validation report
   - Check SharePoint uploads

2. **Set Up Power BI**
   - Import Excel files
   - Add DAX measures
   - Create visualizations
   - Publish to workspace

3. **Review Recommendations**
   - Prioritize by savings
   - Assess risks
   - Create action plan

4. **Schedule Production**
   - Set up monthly execution
   - Configure budget alerts
   - Add Teams webhook

5. **Train Team**
   - Share QUICKSTART.md
   - Walkthrough web interface
   - Document procedures

---

**End of Demonstration Guide**

