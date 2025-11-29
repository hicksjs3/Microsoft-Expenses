"""
Launch the web interface with a new browser window.
"""

import subprocess
import sys
import warnings
import time
import webbrowser
from pathlib import Path

# Suppress urllib3 OpenSSL warning BEFORE any imports (harmless compatibility warning)
warnings.filterwarnings('ignore', message='.*urllib3.*OpenSSL.*')
warnings.filterwarnings('ignore', category=UserWarning, module='urllib3')

def open_new_browser_window(url: str):
    """Open URL in a new browser window."""
    import time
    # macOS - try Comet first, then Safari, then Chrome, then default browser
    print(f"Opening {url} in browser...")
    
    # Try Comet first
    result = subprocess.run(['open', '-n', '-a', 'Comet', url], 
                          capture_output=True, text=True)
    if result.returncode == 0:
        print("✓ Opened in Comet browser")
        return
    
    # Try Safari
    result = subprocess.run(['open', '-n', '-a', 'Safari', url],
                          capture_output=True, text=True)
    if result.returncode == 0:
        print("✓ Opened in Safari browser")
        return
    
    # Try Chrome
    result = subprocess.run(['open', '-n', '-a', 'Google Chrome', url],
                          capture_output=True, text=True)
    if result.returncode == 0:
        print("✓ Opened in Chrome browser")
        return
    
    # Fallback to default browser
    print("Opening in default browser...")
    webbrowser.open(url, new=1)
    time.sleep(1)
    print("✓ Browser should be opening now")

def main():
    """Launch Streamlit app with new browser window."""
    app_path = Path(__file__).parent / 'app.py'
    url = "http://localhost:8501"
    
    print("\n" + "="*60)
    print("  Microsoft Cost Analytics System - Web Interface")
    print("="*60)
    print(f"\nStarting server at: {url}")
    print("Browser will open automatically when ready...")
    print("Press Ctrl+C to stop the server.\n")
    
    # Start Streamlit in background process
    import threading
    import urllib.request
    
    def start_streamlit():
        try:
            subprocess.run([
                sys.executable, '-m', 'streamlit', 'run',
                str(app_path),
                '--server.port', '8501',
                '--server.headless', 'true',
                '--browser.serverAddress', 'localhost',
                '--browser.gatherUsageStats', 'false',
                '--server.runOnSave', 'false'
            ], check=False)
        except KeyboardInterrupt:
            pass
    
    # Start Streamlit in separate thread
    thread = threading.Thread(target=start_streamlit, daemon=True)
    thread.start()
    
    # Wait for server to be ready - check multiple times to ensure it's stable
    print("Starting server", end="", flush=True)
    server_ready = False
    consecutive_successes = 0
    
    for i in range(30):  # Wait up to 30 seconds
        time.sleep(0.5)
        try:
            response = urllib.request.urlopen(url, timeout=1)
            if response.getcode() == 200:
                consecutive_successes += 1
                if consecutive_successes >= 3:  # Server ready after 3 successful checks
                    server_ready = True
                    print(" ✓ READY!")
                    break
            else:
                consecutive_successes = 0
        except:
            consecutive_successes = 0
            if i % 2 == 0:  # Print dot every second
                print(".", end="", flush=True)
    
    if server_ready:
        # Small delay to ensure server is fully ready
        time.sleep(1)
        print("\nOpening browser window...")
        open_new_browser_window(url)
        print(f"\n✓ Server running: {url}")
        print("✓ Browser opened - interface should load now!")
    else:
        print("\n⚠ Server taking longer than expected")
        print("Waiting a bit more before opening browser...")
        time.sleep(3)
        # Check one more time
        try:
            urllib.request.urlopen(url, timeout=2)
            print("Server is ready now!")
            open_new_browser_window(url)
        except:
            print("⚠ Server still not ready, but opening browser anyway...")
            print(f"You can manually refresh the page at: {url}")
            open_new_browser_window(url)
    
    print("\n" + "="*60)
    print("Server is running. Press Ctrl+C to stop.")
    print("="*60 + "\n")
    
    # Keep main thread alive
    try:
        thread.join()
    except KeyboardInterrupt:
        print("\n\nShutting down server...")
        print("Goodbye!\n")
        sys.exit(0)

if __name__ == "__main__":
    main()

