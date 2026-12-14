import os, time
from playwright.sync_api import sync_playwright

storage_path = os.path.expanduser(r"~\.notebooklm\profiles\default\storage_state.json")
os.makedirs(os.path.dirname(storage_path), exist_ok=True)

print("Starting Google NotebookLM Login Helper...")
print("A Chromium browser window will open now.")
print("Please log in to your Google Account in the browser window.")

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    context = browser.new_context()
    page = context.new_page()
    page.goto("https://notebooklm.google.com/")
    
    print("Waiting for you to complete Google login in the browser window...")
    for i in range(120): # wait up to 2 minutes
        time.sleep(2)
        url = page.url
        if "notebooklm.google.com" in url and "accounts.google.com" not in url:
            print("Login detected! Saving authentication state...")
            context.storage_state(path=storage_path)
            print(f"Authentication state successfully saved to: {storage_path}")
            break
    
    browser.close()

print("Login helper finished!")
