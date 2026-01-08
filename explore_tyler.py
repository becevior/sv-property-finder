"""
Quick script to explore Tyler Technologies portal structure.
"""
from playwright.sync_api import sync_playwright
import time

def explore_tyler_portal():
    with sync_playwright() as p:
        # Launch browser
        browser = p.chromium.launch(headless=True)  # headless=True for automation
        page = browser.new_page()

        print("Navigating to Tyler portal...")
        page.goto("https://blainecountyid-web.tylerhost.net/web/")

        # Wait for page to load
        page.wait_for_load_state("networkidle")

        # Take screenshot
        page.screenshot(path="data/exports/tyler_disclaimer.png")
        print("Screenshot saved: tyler_disclaimer.png")

        # Look for "I Accept" button
        try:
            # Try different selectors for the accept button
            selectors = [
                "text=I Accept",
                "button:has-text('Accept')",
                "#acceptButton",
                "input[value='I Accept']",
                "a:has-text('Accept')"
            ]

            for selector in selectors:
                try:
                    if page.locator(selector).count() > 0:
                        print(f"Found accept button with selector: {selector}")
                        page.locator(selector).click()
                        print("Clicked 'I Accept'")
                        break
                except:
                    continue

            # Wait for navigation
            time.sleep(2)
            page.wait_for_load_state("networkidle")

            # Take screenshot after accepting
            page.screenshot(path="data/exports/tyler_after_accept.png")
            print("Screenshot after accept: tyler_after_accept.png")

            # Print current URL
            print(f"Current URL: {page.url}")

            # Look for search options
            print("\nLooking for search-related elements...")

            # Get all links
            links = page.locator("a").all()
            search_links = []
            for link in links[:50]:  # Check first 50 links
                try:
                    text = link.inner_text().lower()
                    href = link.get_attribute('href') or ''
                    if any(keyword in text or keyword in href.lower()
                           for keyword in ['search', 'document', 'record', 'index']):
                        search_links.append((text, href))
                except:
                    pass

            print(f"Found {len(search_links)} search-related links:")
            for text, href in search_links[:10]:
                print(f"  {text[:50]:<50} -> {href}")

            # Look for form inputs
            inputs = page.locator("input").all()
            print(f"\nFound {len(inputs)} input fields")

            # Look for select dropdowns (might be document type selectors)
            selects = page.locator("select").all()
            print(f"Found {len(selects)} dropdown menus")

            for i, select in enumerate(selects[:5]):
                try:
                    label = select.get_attribute('name') or select.get_attribute('id') or f'select_{i}'
                    options = select.locator("option").all()
                    print(f"\nDropdown '{label}' has {len(options)} options:")
                    for opt in options[:10]:
                        print(f"  - {opt.inner_text()}")
                except:
                    pass

            # Get page content to analyze
            html = page.content()
            with open('data/exports/tyler_page.html', 'w') as f:
                f.write(html)
            print("\nFull page HTML saved to: tyler_page.html")

        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            browser.close()

if __name__ == '__main__':
    explore_tyler_portal()
