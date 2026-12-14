import os, time
from playwright.sync_api import sync_playwright

storage_path = os.path.expanduser(r"~\.notebooklm\profiles\default\storage_state.json")
os.makedirs(os.path.dirname(storage_path), exist_ok=True)

print("=======================================================")
print("NOTEBOOKLM SECURE LOGIN UTILITY (STEALTH CHROME)")
print("=======================================================")
print("1. Launching system Google Chrome in stealth mode...")
print("2. Sign in to your Google Account in the opened window.")
print("3. ONCE YOU ARE SIGNED IN & SEE YOUR DASHBOARD:")
print("   COME BACK TO THIS TERMINAL AND PRESS ENTER!")
print("=======================================================")

with sync_playwright() as p:
    # Use system installed Chrome with stealth arguments to bypass 'browser not secure' lock
    try:
        browser = p.chromium.launch(
            channel="chrome",
            headless=False,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"]
        )
    except Exception:
        browser = p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"]
        )
        
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    )
    page = context.new_page()
    
    # Hide navigator.webdriver flag from Google security checks
    page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    
    page.goto("https://notebook.google.com/")
    
    input("\n--> PRESS ENTER HERE IN TERMINAL AFTER YOU SIGN IN... ")
    
    context.storage_state(path=storage_path)
    print(f"\nSUCCESS! Saved authentication state to: {storage_path}\n")
    browser.close()
