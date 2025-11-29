"""
Web-based user interface for Microsoft Cost Analytics System.
Built with Streamlit for easy interaction.
"""

import sys
import warnings

# Suppress urllib3 OpenSSL warning BEFORE any imports (harmless compatibility warning)
warnings.filterwarnings('ignore', message='.*urllib3.*OpenSSL.*')
warnings.filterwarnings('ignore', category=UserWarning, module='urllib3')

from pathlib import Path
import importlib.util
import streamlit as st
from datetime import datetime
import time
import pandas as pd
from loguru import logger

# Also disable urllib3 warnings after import
try:
    import urllib3
    urllib3.disable_warnings()
except:
    pass

# Add parent directory to path
base_path = Path(__file__).parent.parent
sys.path.insert(0, str(base_path))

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

# Load modules
_config_loader = load_module(base_path / 'infra' / 'config_loader.py')
load_config = _config_loader.load_config

_run_refresh = load_module(base_path / 'scripts' / 'run_full_refresh.py')
run_full_refresh = _run_refresh.run_full_refresh

# Page configuration
st.set_page_config(
    page_title="Microsoft Cost Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f4788;
        text-align: center;
        margin-bottom: 2rem;
    }
    .status-box {
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 1rem 0;
    }
    .success-box {
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        color: #155724;
    }
    .error-box {
        background-color: #f8d7da;
        border: 1px solid #f5c6cb;
        color: #721c24;
    }
    .info-box {
        background-color: #d1ecf1;
        border: 1px solid #bee5eb;
        color: #0c5460;
    }
</style>
""", unsafe_allow_html=True)

def main():
    """Main application interface."""
    
    # Header
    st.markdown('<div class="main-header">📊 Microsoft Cost Analytics & Optimization System</div>', unsafe_allow_html=True)
    
    # Sidebar
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Load and display config
        try:
            config = load_config()
            st.success("✓ Configuration loaded")
            
            st.subheader("Current Settings")
            st.text(f"Tenant ID: {config.get('tenant_id', 'Not set')[:20]}...")
            st.text(f"SharePoint: {config.get('sharepoint_site_url', 'Not set')[:30]}...")
            st.text(f"Admin Email: {config.get('admin_email', 'Not set')}")
            
            # Check for required settings
            missing = []
            if not config.get('tenant_id'):
                missing.append("Tenant ID")
            if not config.get('sharepoint_site_url'):
                missing.append("SharePoint Site URL")
            
            if missing:
                st.warning(f"⚠ Missing: {', '.join(missing)}")
            else:
                st.success("✓ All required settings configured")
                
        except Exception as e:
            st.error(f"Configuration error: {e}")
            return
    
    # Main content area
    tab1, tab2, tab3, tab4 = st.tabs(["🚀 Run Refresh", "📈 View Data", "⚙️ Settings", "ℹ️ About"])
    
    with tab1:
        st.header("Run Full Data Refresh")
        st.markdown("""
        This will execute a complete data refresh pipeline:
        1. Harvest invoices from Outlook
        2. Collect M365 usage reports
        3. Collect Teams call records
        4. Export Azure cost data
        5. Normalize all data
        6. Validate data integrity
        7. Generate optimization recommendations
        8. Create executive summary with validation
        9. Generate PDF report
        10. Upload to SharePoint
        """)
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            if st.button("🔄 Start Full Refresh", type="primary", use_container_width=True):
                run_refresh_process()
        
        with col2:
            if st.button("🧪 Test Connection", use_container_width=True):
                test_connection()
        
        # Status area
        if 'refresh_status' in st.session_state:
            display_status(st.session_state.refresh_status)
    
    with tab2:
        st.header("View Data Files")
        st.markdown("View generated data files and reports.")
        
        data_dir = Path(config.get('local_data_path', './data'))
        output_dir = Path(config.get('local_output_path', './output'))
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("📁 Data Files")
            if data_dir.exists():
                data_files = list(data_dir.glob('*.xlsx'))
                if data_files:
                    for file in sorted(data_files):
                        file_size = file.stat().st_size / 1024  # KB
                        mod_time = datetime.fromtimestamp(file.stat().st_mtime)
                        st.text(f"📄 {file.name}")
                        st.caption(f"   Size: {file_size:.1f} KB | Modified: {mod_time.strftime('%Y-%m-%d %H:%M')}")
                else:
                    st.info("No data files found. Run a refresh to generate data.")
            else:
                st.info("Data directory does not exist yet.")
        
        with col2:
            st.subheader("📊 Reports & Recommendations")
            if output_dir.exists():
                report_files = list(output_dir.glob('**/*.xlsx')) + list(output_dir.glob('**/*.pdf'))
                if report_files:
                    for file in sorted(report_files):
                        file_size = file.stat().st_size / 1024  # KB
                        mod_time = datetime.fromtimestamp(file.stat().st_mtime)
                        st.text(f"📄 {file.name}")
                        st.caption(f"   Size: {file_size:.1f} KB | Modified: {mod_time.strftime('%Y-%m-%d %H:%M')}")
                else:
                    st.info("No reports found. Run a refresh to generate reports.")
            else:
                st.info("Output directory does not exist yet.")
    
    with tab3:
        st.header("Settings")
        st.markdown("Configure system settings. Edit `infra/config.yaml` directly for full configuration.")
        
        st.info("💡 For advanced configuration, edit the `infra/config.yaml` file directly.")
        
        # Display current config values
        st.subheader("Current Configuration")
        st.json({
            "Tenant ID": config.get('tenant_id', 'Not set'),
            "SharePoint Site": config.get('sharepoint_site_url', 'Not set'),
            "Admin Email": config.get('admin_email', 'Not set'),
            "Lookback Days": config.get('lookback_days', 90),
            "Budget Threshold": f"{config.get('budget_threshold_percent', 80)}%",
            "Canadian Storage Only": config.get('canadian_storage_only', True)
        })
    
    with tab4:
        st.header("About")
        st.markdown("""
        ## Microsoft Cost Analytics & Optimization System
        
        Automated assistant and dashboard that aggregates monthly costs across Microsoft estate 
        (Azure + Microsoft 365 + Teams telephony), correlates cost with usage, generates optimization 
        recommendations, flags security risks, and publishes executive PDF reports monthly.
        
        ### Features
        - **Data Ingestion**: Automatically harvests invoices, collects usage reports, exports Azure costs
        - **Cost Analysis**: Aggregates costs by service, SKU, and month
        - **Optimization**: M365 license optimization and Azure cost optimization recommendations
        - **Security**: MFA enforcement tracking, data residency checks
        - **Reporting**: Executive PDF reports and Teams notifications
        
        ### Version
        v1.0
        
        ### Support
        For issues or questions, check the README.md file or review validation reports.
        """)


def run_refresh_process():
    """Run the full refresh process with progress tracking."""
    progress_bar = st.progress(0)
    status_text = st.empty()
    results_area = st.empty()
    
    try:
        status_text.text("Starting full data refresh...")
        progress_bar.progress(10)
        
        # Run the refresh
        result = run_full_refresh()
        
        progress_bar.progress(100)
        
        if result.get('success'):
            # Check for warnings
            if result.get('warnings'):
                status_text.warning(f"⚠ Refresh completed with warnings: {result.get('warnings')}")
            else:
                status_text.success("✓ Refresh completed successfully!")
            
            # Display results
            with results_area.container():
                st.markdown('<div class="success-box status-box">', unsafe_allow_html=True)
                st.subheader("Refresh Results")
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    invoice_count = result.get('invoice_lines', 0)
                    if invoice_count == 0:
                        st.metric("Invoice Lines", invoice_count, help="No invoices found. Check Mail.Read permission and ensure invoice emails exist.")
                    else:
                        # Calculate total invoice amount
                        try:
                            import pandas as pd
                            invoice_df = pd.read_excel(Path(config.get('local_data_path', './data')) / 'InvoiceLines.xlsx')
                            total_amount = invoice_df['TotalAmount'].sum() if 'TotalAmount' in invoice_df.columns else 0
                            st.metric("Invoice Lines", invoice_count, f"Total: ${total_amount:,.2f}")
                        except:
                            st.metric("Invoice Lines", invoice_count)
                    st.metric("Azure Records", result.get('azure_records', 0))
                
                with col2:
                    m365_count = result.get('m365_recommendations', 0)
                    # Calculate potential savings
                    try:
                        import pandas as pd
                        rec_df = pd.read_excel(Path(config.get('local_output_path', './output')) / 'recommendations' / 'M365_Recommendations.xlsx')
                        total_savings = rec_df['AnnualizedSavings'].sum() if 'AnnualizedSavings' in rec_df.columns else 0
                        st.metric("M365 Recommendations", m365_count, f"Potential savings: ${total_savings:,.0f}/yr")
                    except:
                        st.metric("M365 Recommendations", m365_count)
                    st.metric("Azure Recommendations", result.get('azure_recommendations', 0))
                
                with col3:
                    st.metric("Security Risks", result.get('security_risks', 0))
                    st.metric("Anomalies", result.get('anomalies', 0))
                
                st.text(f"Duration: {result.get('duration_seconds', 0):.2f} seconds")
                
                # Show executive summary link
                try:
                    from pathlib import Path
                    from datetime import datetime
                    exec_summary_path = Path(config.get('local_output_path', './output')) / f'Executive_Summary_{datetime.now().strftime("%Y-%m-%d")}.xlsx'
                    if exec_summary_path.exists():
                        st.success(f"📋 **Executive Summary:** `{exec_summary_path.name}`")
                        st.info("**Action Items tab:** Validated recommendations ready for IT review")
                        st.info("**Review Required tab:** Items needing manual verification")
                except:
                    pass
                
                st.text(f"PDF Report: {result.get('pdf_path', 'N/A')}")
                
                # Add data completeness check
                try:
                    from reporting.executive_summary import ExecutiveSummaryGenerator
                    exec_gen = ExecutiveSummaryGenerator()
                    completeness = exec_gen.validate_data_completeness(config.get('local_data_path', './data'))
                    
                    if not completeness['complete']:
                        st.warning("⚠️ **Data Incomplete** - Recommendations may not be accurate")
                        for warning in completeness['warnings']:
                            st.text(f"  • {warning}")
                    else:
                        st.success("✓ **Data Complete** - Recommendations are validated")
                except Exception as e:
                    # Silently handle - data completeness check is optional
                    logger.debug(f"Could not check data completeness: {e}")
                    pass
                
                # Add summary of what this means
                st.markdown("---")
                st.subheader("📊 What This Means")
                
                col1, col2 = st.columns(2)
                with col1:
                    if invoice_count > 0:
                        try:
                            invoice_df = pd.read_excel(Path(config.get('local_data_path', './data')) / 'InvoiceLines.xlsx')
                            total_monthly = invoice_df['TotalAmount'].sum() if 'TotalAmount' in invoice_df.columns else 0
                            st.info(f"**Monthly Spend:** ${total_monthly:,.2f}\n\n**Annual Spend:** ${total_monthly * 12:,.2f}")
                        except:
                            st.info(f"Found {invoice_count} invoice line items")
                    else:
                        st.warning("**No invoices found** - Check Mail.Read permission or invoice emails in mailbox")
                
                with col2:
                    if m365_count > 0:
                        try:
                            rec_df = pd.read_excel(Path(config.get('local_output_path', './output')) / 'recommendations' / 'M365_Recommendations.xlsx')
                            total_savings = rec_df['AnnualizedSavings'].sum() if 'AnnualizedSavings' in rec_df.columns else 0
                            inactive_count = len(rec_df[rec_df['Action'] == 'remove']) if 'Action' in rec_df.columns else 0
                            st.success(f"**{inactive_count} inactive users** found\n\n**Potential annual savings:** ${total_savings:,.0f}\n\n*Review M365_Recommendations.xlsx for details*")
                        except:
                            st.info(f"{m365_count} recommendations generated")
                    else:
                        st.info("No M365 recommendations")
                
                if result.get('warnings'):
                    st.warning(f"⚠️ {result.get('warnings')}")
                
                st.markdown('</div>', unsafe_allow_html=True)
            
            st.session_state.refresh_status = {
                'success': True,
                'result': result
            }
        else:
            error_msg = result.get('error', 'Unknown error')
            status_text.error(f"✗ Refresh failed: {error_msg}")
            
            # Provide helpful error messages
            if '404' in str(error_msg) and 'messages' in str(error_msg):
                st.error("""
                **Mail API Error Detected**
                
                The system couldn't access your mailbox. This usually means:
                1. **Mail.Read permission not granted** - Re-authenticate and grant Mail.Read permission
                2. **No invoice emails found** - Check if invoice emails exist in your inbox
                3. **Emails in different folder** - Invoice emails might be in a different mailbox folder
                
                **Solution**: Click "Test Connection" to re-authenticate, or continue - other data sources will still work.
                """)
            
            st.session_state.refresh_status = {
                'success': False,
                'error': error_msg
            }
            
    except Exception as e:
        progress_bar.progress(0)
        status_text.error(f"✗ Error: {str(e)}")
        st.exception(e)
        st.session_state.refresh_status = {
            'success': False,
            'error': str(e)
        }


def test_connection():
    """Test SharePoint and authentication connection."""
    try:
        # Step 1: Get authentication token (this will prompt if needed)
        st.info("🔐 **Step 1: Authentication**")
        
        from infra.auth_helper import AuthHelper
        from pathlib import Path
        
        auth_helper = AuthHelper()
        cache_file = Path(__file__).parent.parent / '.token_cache.json'
        has_cache = cache_file.exists()
        
        if has_cache:
            st.write("**Using cached authentication** - No sign-in required!")
            st.write("If you need to re-authenticate, delete `.token_cache.json` and try again.")
        else:
            st.write("A browser window will open. Please:")
            st.write("1. Sign in as: **jhicks.admin@sensortechcanada.com**")
            st.write("2. Grant all requested permissions")
            st.write("3. This will be cached - you won't need to sign in again!")
        
        with st.spinner("Checking authentication..."):
            token = auth_helper.get_graph_token()
            if has_cache:
                st.success("✓ Using cached token - Authentication successful!")
            else:
                st.success("✓ Authentication successful! Token cached for future use.")
        
        # Step 2: Test SharePoint connection
        st.info("🔗 **Step 2: Testing SharePoint Connection**")
        from storage.upload_to_sharepoint import SharePointUploader
        uploader = SharePointUploader()
        
        with st.spinner("Testing SharePoint connection..."):
            site_id = uploader._get_site_id()
            if site_id:
                st.success(f"✓ SharePoint connected! Site ID: {site_id[:50]}...")
                drive_id = uploader._get_drive_id(site_id)
                if drive_id:
                    st.success(f"✓ Document library accessed! Drive ID: {drive_id[:50]}...")
                    st.success("✅ **All systems ready!** You can now run the full refresh.")
                else:
                    st.warning("⚠ Could not access document library")
            else:
                st.error("✗ Could not connect to SharePoint")
                
    except Exception as e:
        st.error(f"Test error: {e}")
        st.exception(e)


def display_status(status):
    """Display refresh status."""
    if status.get('success'):
        st.success("Last refresh completed successfully!")
        if 'result' in status:
            result = status['result']
            st.json(result)
    else:
        st.error(f"Last refresh failed: {status.get('error', 'Unknown error')}")


if __name__ == "__main__":
    main()

