"""
Simple command-line menu interface for Microsoft Cost Analytics System.
"""

import sys
from pathlib import Path
import importlib.util

base_path = Path(__file__).parent.parent
sys.path.insert(0, str(base_path))

def load_module(file_path):
    """Load a Python module from a file path."""
    spec = importlib.util.spec_from_file_location("module", file_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

# Load modules
_config_loader = load_module(base_path / 'infra' / 'config_loader.py')
load_config = _config_loader.load_config

_run_refresh = load_module(base_path / 'scripts' / 'run_full_refresh.py')
run_full_refresh = _run_refresh.run_full_refresh

_test_sharepoint = load_module(base_path / 'scripts' / 'test_sharepoint.py')

def print_header():
    """Print application header."""
    print("\n" + "=" * 60)
    print("  Microsoft Cost Analytics & Optimization System")
    print("=" * 60 + "\n")

def print_menu():
    """Print main menu options."""
    print("Main Menu:")
    print("  1. Run Full Data Refresh")
    print("  2. Test SharePoint Connection")
    print("  3. View Configuration")
    print("  4. View Data Files")
    print("  5. Exit")
    print()

def view_configuration():
    """Display current configuration."""
    try:
        config = load_config()
        print("\n" + "-" * 60)
        print("Current Configuration")
        print("-" * 60)
        print(f"Tenant ID: {config.get('tenant_id', 'Not set')}")
        print(f"SharePoint Site: {config.get('sharepoint_site_url', 'Not set')}")
        print(f"Admin Email: {config.get('admin_email', 'Not set')}")
        print(f"Lookback Days: {config.get('lookback_days', 90)}")
        print(f"Budget Threshold: {config.get('budget_threshold_percent', 80)}%")
        print(f"Canadian Storage Only: {config.get('canadian_storage_only', True)}")
        print("-" * 60 + "\n")
    except Exception as e:
        print(f"\n✗ Error loading configuration: {e}\n")

def view_data_files():
    """List available data files."""
    try:
        config = load_config()
        data_dir = Path(config.get('local_data_path', './data'))
        output_dir = Path(config.get('local_output_path', './output'))
        
        print("\n" + "-" * 60)
        print("Data Files")
        print("-" * 60)
        
        if data_dir.exists():
            data_files = list(data_dir.glob('*.xlsx'))
            if data_files:
                print(f"\nFound {len(data_files)} data file(s):")
                for file in sorted(data_files):
                    file_size = file.stat().st_size / 1024  # KB
                    print(f"  📄 {file.name} ({file_size:.1f} KB)")
            else:
                print("\nNo data files found. Run a refresh to generate data.")
        else:
            print("\nData directory does not exist yet.")
        
        print("\n" + "-" * 60)
        print("Reports & Recommendations")
        print("-" * 60)
        
        if output_dir.exists():
            report_files = list(output_dir.glob('**/*.xlsx')) + list(output_dir.glob('**/*.pdf'))
            if report_files:
                print(f"\nFound {len(report_files)} report file(s):")
                for file in sorted(report_files):
                    file_size = file.stat().st_size / 1024  # KB
                    print(f"  📄 {file.name} ({file_size:.1f} KB)")
            else:
                print("\nNo reports found. Run a refresh to generate reports.")
        else:
            print("\nOutput directory does not exist yet.")
        
        print()
        
    except Exception as e:
        print(f"\n✗ Error viewing files: {e}\n")

def run_refresh():
    """Run full data refresh."""
    print("\n" + "-" * 60)
    print("Starting Full Data Refresh")
    print("-" * 60)
    print("\nThis will:")
    print("  1. Harvest invoices from Outlook")
    print("  2. Collect M365 usage reports")
    print("  3. Export Azure cost data")
    print("  4. Generate recommendations")
    print("  5. Create PDF report")
    print("  6. Upload to SharePoint")
    print()
    
    response = input("Continue? (y/n): ").strip().lower()
    if response != 'y':
        print("Cancelled.\n")
        return
    
    print("\nRunning refresh... This may take several minutes.\n")
    
    try:
        result = run_full_refresh()
        
        print("\n" + "-" * 60)
        if result.get('success'):
            print("✓ Refresh Completed Successfully!")
            print("-" * 60)
            print(f"Invoice Lines: {result.get('invoice_lines', 0)}")
            print(f"Azure Records: {result.get('azure_records', 0)}")
            print(f"M365 Recommendations: {result.get('m365_recommendations', 0)}")
            print(f"Azure Recommendations: {result.get('azure_recommendations', 0)}")
            print(f"Security Risks: {result.get('security_risks', 0)}")
            print(f"Anomalies: {result.get('anomalies', 0)}")
            print(f"Duration: {result.get('duration_seconds', 0):.2f} seconds")
            print(f"PDF Report: {result.get('pdf_path', 'N/A')}")
        else:
            print("✗ Refresh Failed")
            print("-" * 60)
            print(f"Error: {result.get('error', 'Unknown error')}")
        print()
        
    except KeyboardInterrupt:
        print("\n\nRefresh cancelled by user.\n")
    except Exception as e:
        print(f"\n✗ Error during refresh: {e}\n")

def test_connection():
    """Test SharePoint connection."""
    print("\n" + "-" * 60)
    print("Testing SharePoint Connection")
    print("-" * 60 + "\n")
    
    try:
        success = _test_sharepoint.main()
        print()
        if success:
            print("✓ Connection test passed!\n")
        else:
            print("✗ Connection test failed!\n")
    except Exception as e:
        print(f"\n✗ Test error: {e}\n")

def main():
    """Main menu loop."""
    print_header()
    
    while True:
        print_menu()
        try:
            choice = input("Select an option (1-5): ").strip()
            
            if choice == '1':
                run_refresh()
            elif choice == '2':
                test_connection()
            elif choice == '3':
                view_configuration()
            elif choice == '4':
                view_data_files()
            elif choice == '5':
                print("\nGoodbye!\n")
                break
            else:
                print("\nInvalid option. Please select 1-5.\n")
                
        except KeyboardInterrupt:
            print("\n\nGoodbye!\n")
            break
        except Exception as e:
            print(f"\n✗ Error: {e}\n")

if __name__ == "__main__":
    main()

