"""
Diagnostic script to understand Tyler portal search flow.
"""
from playwright.sync_api import sync_playwright
import time

def test_search_flow():
    with sync_playwright() as p:
        # Run headless but save screenshots at each step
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

        # Navigate to search form
        print("3. Navigating to search form...")
        page.goto("https://blainecountyid-web.tylerhost.net/web/search/DOCSEARCH278S3")
        page.wait_for_load_state("networkidle")
        time.sleep(3)

        page.screenshot(path="data/exports/flow_01_search_form.png")

        # Fill in ONE document type
        print("4. Filling in 'JUDGMENT' document type...")
        doc_field = page.locator("#field_selfservice_documentTypes")
        doc_field.click()
        time.sleep(0.5)
        doc_field.fill("JUDGMENT")
        time.sleep(2)

        # Click the matching autocomplete item
        print("5. Selecting from autocomplete...")
        try:
            page.locator("#field_selfservice_documentTypes-aclist li:has-text('JUDGMENT')").first.click()
            time.sleep(1)
        except:
            print("   Could not click autocomplete, trying Enter...")
            doc_field.press("Enter")
            time.sleep(1)

        page.screenshot(path="data/exports/flow_02_doc_type_selected.png")

        # Fill in dates
        print("6. Filling in date range...")
        page.locator("#field_RecordingDateID_DOT_StartDate").fill("01/01/2024")
        page.locator("#field_RecordingDateID_DOT_EndDate").fill("01/06/2026")
        time.sleep(1)

        page.screenshot(path="data/exports/flow_03_dates_filled.png")

        # Click search button
        print("7. Clicking search button...")
        print(f"   Current URL: {page.url}")

        page.locator("#searchButton").click()

        # Wait and see what happens
        print("8. Waiting to see what happens...")
        time.sleep(10)  # Wait 10 seconds

        print(f"   New URL: {page.url}")

        page.screenshot(path="data/exports/flow_04_after_search_click.png")

        # Save HTML
        with open('data/exports/flow_04_after_search.html', 'w') as f:
            f.write(page.content())

        print("\n9. Done! Check screenshots and HTML in data/exports/")

        browser.close()

if __name__ == '__main__':
    test_search_flow()
