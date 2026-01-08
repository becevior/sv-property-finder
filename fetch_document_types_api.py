"""
Fetch document types directly from Tyler portal API endpoint.
"""
from playwright.sync_api import sync_playwright
import time
import json

def fetch_document_types():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()

        print("Navigating to Tyler portal...")
        page.goto("https://blainecountyid-web.tylerhost.net/web/")
        page.wait_for_load_state("networkidle")

        # Accept disclaimer
        try:
            page.locator("text=I Accept").click()
            time.sleep(2)
            print("Accepted disclaimer")
        except:
            print("Disclaimer already accepted or not found")

        # Try to fetch document types from the API endpoint
        print("\nFetching document types from API endpoint...")
        api_url = "https://blainecountyid-web.tylerhost.net/web/search/documentTypes/DOCSEARCH278S3"

        # Navigate to the API endpoint
        response = page.goto(api_url)
        page.wait_for_load_state("networkidle")

        # Get the response text
        content = page.content()

        # Try to extract JSON or HTML
        try:
            # Check if it's JSON
            data = json.loads(page.locator('body').inner_text())
            print(f"Got JSON response with {len(data)} items")
            document_types = data
        except:
            # It's HTML, parse it
            print("Response is HTML, parsing...")
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(content, 'html.parser')

            # Look for list items or structured data
            items = soup.find_all('li')
            print(f"Found {len(items)} li elements")

            document_types = []
            for item in items:
                text = item.get_text().strip()
                if text and len(text) > 3:  # Filter out empty or very short items
                    document_types.append(text)
                    if any(keyword in text.lower() for keyword in ['lien', 'lis pendens', 'default', 'foreclos', 'judgment']):
                        print(f"  ✓ {text}")

        print(f"\n{'='*80}")
        print(f"TOTAL DOCUMENT TYPES FOUND: {len(document_types)}")
        print(f"{'='*80}\n")

        # Save to files
        with open('data/exports/document_types_list.txt', 'w') as f:
            for dt in sorted(document_types):
                f.write(f"{dt}\n")

        with open('data/exports/document_types.json', 'w') as f:
            json.dump(sorted(document_types), f, indent=2)

        print("Saved to:")
        print("  - data/exports/document_types_list.txt")
        print("  - data/exports/document_types.json")

        # Print distress-related types
        distress_keywords = ['lien', 'lis pendens', 'default', 'foreclos', 'nod', 'trustee', 'judgment', 'tax']
        distress_types = [dt for dt in document_types if any(kw in dt.lower() for kw in distress_keywords)]

        if distress_types:
            print(f"\n\nDISTRESS-RELATED DOCUMENT TYPES ({len(distress_types)}):")
            print("="*80)
            for dt in sorted(distress_types):
                print(f"  • {dt}")

        browser.close()

if __name__ == '__main__':
    fetch_document_types()
