"""
Test if document links work directly.
"""
from playwright.sync_api import sync_playwright
import time

def test_document_link():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        print("1. Navigating to Tyler portal...")
        page.goto("https://blainecountyid-web.tylerhost.net/web/")
        page.wait_for_load_state("networkidle")

        # Accept disclaimer
        try:
            page.locator("text=I Accept").click()
            time.sleep(2)
            print("2. Accepted disclaimer")
        except:
            print("2. Disclaimer already accepted")

        # Try navigating directly to a document
        doc_url = "https://blainecountyid-web.tylerhost.net/web/document/DOCC715811?search=DOCSEARCH278S3"
        print(f"\n3. Navigating to document: {doc_url}")

        page.goto(doc_url)
        page.wait_for_load_state("networkidle")
        time.sleep(3)

        print(f"4. Current URL: {page.url}")

        # Check for error messages
        error_text = page.locator("text=/error|not found|invalid/i").first
        if error_text.count() > 0:
            print(f"5. Error found: {error_text.inner_text()}")
        else:
            print("5. No error text found - document may have loaded")

        # Save screenshot
        page.screenshot(path="data/exports/document_test.png")
        print("6. Screenshot saved to document_test.png")

        # Save HTML
        with open('data/exports/document_test.html', 'w') as f:
            f.write(page.content())
        print("7. HTML saved to document_test.html")

        browser.close()

if __name__ == '__main__':
    test_document_link()
