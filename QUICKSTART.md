# Quick Start Guide

## Starting the Application

### Option 1: Web Interface (Recommended)

Run the startup script:
```bash
./start_app.sh
```

Select option 1 for the web interface. **A new browser window will automatically open in Comet** at `http://localhost:8501`

### Option 2: Direct Web Interface

```bash
python3 scripts/launch_web.py
```

This will start the server and open a new browser window automatically.

### Option 3: Command Line Menu

```bash
python3 scripts/cli_menu.py
```

## First Time Setup

1. **Configure Settings**
   - Edit `infra/config.yaml`
   - Set your Tenant ID (already configured)
   - Set SharePoint Site URL (already configured)
   - Add Azure Subscription IDs if needed

2. **Test Connection**
   - In the web interface, click "Test Connection"
   - Or run: `python3 scripts/test_sharepoint.py`
   - This verifies authentication and SharePoint access

3. **Run First Refresh**
   - Click "Start Full Refresh" in the web interface
   - Or select option 1 in the CLI menu
   - First run may take 5-10 minutes

## Web Interface Features

### Run Refresh Tab
- **Start Full Refresh**: Executes complete data pipeline
- **Test Connection**: Verifies SharePoint and authentication

### View Data Tab
- Lists all generated Excel files
- Shows reports and recommendations
- Displays file sizes and modification dates

### Settings Tab
- View current configuration
- See what settings are configured

### About Tab
- System information and features

## Troubleshooting

**Web interface won't start:**
- Make sure Streamlit is installed: `python3 -m pip install --user streamlit`
- Check if port 8501 is available

**Authentication fails:**
- You'll be prompted to authenticate in browser
- Make sure you use the admin account: jhicks.admin@sensortechcanada.com
- Grant all requested permissions

**SharePoint upload fails:**
- Verify SharePoint site URL is correct
- Check that you have write permissions to the document library
- Test connection first using the "Test Connection" button

## Next Steps

After your first refresh:
1. Check the `data/` folder for Excel files
2. Check the `output/` folder for PDF reports and recommendations
3. Review the validation report in `output/validation_report.txt`
4. Upload files to SharePoint (done automatically)
5. Import Excel files into Power BI for visualization

