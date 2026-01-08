"""
Extract document types from Tyler portal.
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

        # The list has data-filter-reveal which hides items until you interact
        # Let's extract from the raw HTML source instead
        print("Extracting document types from HTML source...")

        html = page.content()

        # Save HTML for debugging
        with open('data/exports/current_run.html', 'w') as f:
            f.write(html)
        print("Saved current HTML to current_run.html")

        # Use BeautifulSoup to parse
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, 'html.parser')

        # Find the aclist container
        aclist = soup.find('ul', id='field_selfservice_documentTypes-aclist')

        document_types = []

        if aclist:
            print(f"Found aclist container")
            # Find all li items with class acItem
            items = aclist.find_all('li', class_='acItem')
            print(f"Found {len(items)} li items with class acItem")

            # Debug: print first few li tags
            all_lis = aclist.find_all('li')
            print(f"Total li elements in aclist: {len(all_lis)}")
            if all_lis:
                print(f"First li HTML: {str(all_lis[0])[:200]}")

            for item in items:
                text = item.get_text().strip()
                if text:
                    document_types.append(text)
        else:
            print("ERROR: Could not find document type list in HTML")
            # Check if it exists with different attributes
            all_uls = soup.find_all('ul')
            print(f"Total ul elements in page: {len(all_uls)}")
            for ul in all_uls[:5]:
                ul_id = ul.get('id', '')
                if 'document' in ul_id.lower() or 'aclist' in ul_id.lower():
                    print(f"  Found related ul: {ul_id}")

        count = len(document_types)

        # Only loop through locators if we didn't use HTML extraction
        if count > 0 and len(document_types) == 0:
            for i in range(count):
                try:
                    item = doc_list.nth(i)
                    text = item.inner_text().strip()
                    if text:
                        document_types.append(text)
                except Exception as e:
                    print(f"Error extracting item {i}: {e}")
                    pass

        # Print highlighted types
        print("\nDistress-related document types found:")
        for text in document_types:
            if any(keyword in text.lower() for keyword in ['lien', 'lis pendens', 'default', 'foreclos', 'nod', 'trustee', 'judgment']):
                print(f"  ✓ {text}")

        print(f"\\n\\n{'='*80}")
        print(f"TOTAL DOCUMENT TYPES FOUND: {len(document_types)}")
        print(f"{'='*80}\\n")

        # Save to file
        with open('data/exports/document_types_list.txt', 'w') as f:
            for dt in sorted(document_types):
                f.write(f"{dt}\\n")

        with open('data/exports/document_types.json', 'w') as f:
            json.dump(sorted(document_types), f, indent=2)

        print("Saved to:")
        print("  - data/exports/document_types_list.txt")
        print("  - data/exports/document_types.json")

        # Print distress-related types
        distress_keywords = ['lien', 'lis pendens', 'default', 'foreclos', 'nod', 'trustee', 'judgment', 'tax']
        distress_types = [dt for dt in document_types if any(kw in dt.lower() for kw in distress_keywords)]

        if distress_types:
            print(f"\\n\\nDISTRESS-RELATED DOCUMENT TYPES ({len(distress_types)}):")
            print("="*80)
            for dt in sorted(distress_types):
                print(f"  • {dt}")

        browser.close()

if __name__ == '__main__':
    extract_document_types()
