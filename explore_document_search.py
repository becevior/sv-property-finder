"""
Explore Tyler portal document search functionality.
"""
from playwright.sync_api import sync_playwright
import time
import json

def explore_document_search():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        print("Navigating to Tyler portal...")
        page.goto("https://blainecountyid-web.tylerhost.net/web/")
        page.wait_for_load_state("networkidle")

        # Accept disclaimer
        try:
            page.locator("text=I Accept").click()
            time.sleep(2)
            page.wait_for_load_state("networkidle")
            print("Accepted disclaimer")
        except:
            print("Disclaimer already accepted or not found")

        # Navigate to document search selection page
        print("\nNavigating to document search selection page...")
        page.goto("https://blainecountyid-web.tylerhost.net/web/action/ACTIONGROUP49S2")
        page.wait_for_load_state("networkidle")
        time.sleep(2)

        # Click on "Official Records Search and Copies - Web"
        print("Clicking on 'Official Records Search and Copies - Web'...")
        page.goto("https://blainecountyid-web.tylerhost.net/web/search/DOCSEARCH278S3")
        page.wait_for_load_state("networkidle")
        time.sleep(3)  # Give it time to load the form

        # Take screenshot
        page.screenshot(path="data/exports/document_search.png")
        print("Screenshot saved: document_search.png")

        # Look for document type dropdowns/selects
        print("\nLooking for document type selectors...")
        selects = page.locator("select").all()
        print(f"Found {len(selects)} dropdown menus")

        document_types = {}
        for i, select in enumerate(selects):
            try:
                name = select.get_attribute('name') or select.get_attribute('id') or f'select_{i}'
                label_text = ""
                try:
                    # Try to find associated label
                    select_id = select.get_attribute('id')
                    if select_id:
                        label = page.locator(f"label[for='{select_id}']").first
                        if label.count() > 0:
                            label_text = label.inner_text()
                except:
                    pass

                options = select.locator("option").all()
                option_values = []

                print(f"\n{name} ({label_text if label_text else 'no label'}):")
                print(f"  {len(options)} options found")

                for opt in options[:50]:  # Limit to first 50
                    try:
                        value = opt.get_attribute('value') or ''
                        text = opt.inner_text()
                        option_values.append({'value': value, 'text': text})

                        # Highlight interesting document types
                        if any(keyword in text.lower() for keyword in ['lien', 'lis pendens', 'default', 'foreclos', 'judgment', 'nod', 'trustee']):
                            print(f"  ✓ {text} (value: {value})")
                    except:
                        pass

                document_types[name] = {
                    'label': label_text,
                    'options': option_values
                }

            except Exception as e:
                print(f"Error processing dropdown {i}: {e}")

        # Save document types to JSON
        with open('data/exports/document_types.json', 'w') as f:
            json.dump(document_types, f, indent=2)
        print("\n\nDocument types saved to: document_types.json")

        # Look for date range inputs
        print("\nLooking for date inputs...")
        date_inputs = page.locator("input[type='date'], input[type='text'][name*='date' i], input[type='text'][id*='date' i]").all()
        print(f"Found {len(date_inputs)} date-related inputs")

        for inp in date_inputs[:10]:
            try:
                name = inp.get_attribute('name') or inp.get_attribute('id') or 'unknown'
                placeholder = inp.get_attribute('placeholder') or ''
                print(f"  {name}: {placeholder}")
            except:
                pass

        # Look for search buttons
        print("\nLooking for search buttons...")
        buttons = page.locator("button, input[type='submit']").all()
        search_buttons = []
        for btn in buttons:
            try:
                text = btn.inner_text() or btn.get_attribute('value') or ''
                if any(keyword in text.lower() for keyword in ['search', 'find', 'submit', 'go']):
                    search_buttons.append(text)
                    print(f"  - {text}")
            except:
                pass

        # Save full HTML
        html = page.content()
        with open('data/exports/document_search.html', 'w') as f:
            f.write(html)
        print("\nFull search page HTML saved to: document_search.html")

        print(f"\n✓ Found {len(document_types)} dropdown selectors")
        print(f"✓ Found {len(date_inputs)} date inputs")
        print(f"✓ Found {len(search_buttons)} search buttons")

        browser.close()

if __name__ == '__main__':
    explore_document_search()
