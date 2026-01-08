"""
Extract document types by triggering JavaScript and waiting for list population.
"""
from playwright.sync_api import sync_playwright
import time
import json

def extract_document_types():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        print("Navigating to Tyler portal...")
        page.goto("https://blainecountyid-web.tylerhost.net/web/")
        page.wait_for_load_state("networkidle")

        # Accept disclaimer
        page.locator("text=I Accept").click()
        time.sleep(2)

        # Navigate to search form
        print("Navigating to search form...")
        page.goto("https://blainecountyid-web.tylerhost.net/web/search/DOCSEARCH278S3")
        page.wait_for_load_state("networkidle")
        time.sleep(3)

        # Focus on the document types field to trigger JavaScript initialization
        print("Triggering document type list...")
        doc_type_field = page.locator("#field_selfservice_documentTypes")
        doc_type_field.click()
        time.sleep(1)

        # Type a space or empty string to show all items
        doc_type_field.fill(" ")
        time.sleep(2)

        # Wait for the list to be populated
        # The li items should appear in #field_selfservice_documentTypes-aclist
        print("Waiting for list to populate...")

        try:
            # Wait for at least one acItem to appear
            page.wait_for_selector("#field_selfservice_documentTypes-aclist li.acItem", timeout=10000)
            print("List items appeared!")
        except:
            print("Timeout waiting for list items")

        # Now get the items
        doc_list = page.locator("#field_selfservice_documentTypes-aclist li.acItem")
        count = doc_list.count()
        print(f"Found {count} document types")

        document_types = []

        for i in range(count):
            try:
                item = doc_list.nth(i)
                text = item.inner_text().strip()
                if text:
                    document_types.append(text)
            except Exception as e:
                print(f"Error extracting item {i}: {e}")

        # If that didn't work, try getting from HTML
        if len(document_types) == 0:
            print("\nFalling back to HTML extraction...")
            html = page.content()
            with open('data/exports/after_interaction.html', 'w') as f:
                f.write(html)
            print("Saved HTML to after_interaction.html")

            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html, 'html.parser')
            aclist = soup.find('ul', id='field_selfservice_documentTypes-aclist')

            if aclist:
                items = aclist.find_all('li', class_='acItem')
                print(f"Found {len(items)} items in HTML")
                for item in items:
                    text = item.get_text().strip()
                    if text:
                        document_types.append(text)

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
    extract_document_types()
