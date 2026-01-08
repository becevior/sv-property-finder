"""
Scrape distress-related documents from Tyler Technologies recorder portal.

This script:
1. Searches for key distress document types (liens, notices of default, foreclosures)
2. Filters by date range
3. Extracts document details and associated property/owner information
4. Saves to database

Usage:
    python scripts/scrape_tyler_documents.py
    python scripts/scrape_tyler_documents.py --days-back 365
    python scripts/scrape_tyler_documents.py --doc-types "LIS PENDENS" "NOTICE OF DEFAULT"
"""
import argparse
import logging
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Optional
import time

from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Priority distress document types (ordered by signal strength)
PRIORITY_DOC_TYPES = [
    "LIS PENDENS",
    "NOTICE OF DEFAULT",
    "NOTICE OF DEFAULT, TRUSTEE SALE & THEIR AMENDMENTS",
    "FORECLOSURE",
    "TRUSTEE SALE DEED",
    "NOTICE OF CLAIM OF LIEN MECHANICS",
    "FEDERALTAX LIEN",
    "STATE TAX LIENS, CONTINUATIONS&RENEWALS",
    "COUNTY LIEN",
    "JUDGMENT",
]


def navigate_to_search(page) -> bool:
    """
    Navigate to Tyler portal search page and accept disclaimer.

    Returns:
        True if successful, False otherwise
    """
    try:
        logger.info("Navigating to Tyler portal...")
        page.goto("https://blainecountyid-web.tylerhost.net/web/")
        page.wait_for_load_state("networkidle")

        # Accept disclaimer
        try:
            page.locator("text=I Accept").click()
            time.sleep(2)
            logger.info("Accepted disclaimer")
        except:
            logger.info("Disclaimer already accepted or not found")

        # Navigate to search form
        logger.info("Navigating to document search...")
        page.goto("https://blainecountyid-web.tylerhost.net/web/search/DOCSEARCH278S3")
        page.wait_for_load_state("networkidle")
        time.sleep(3)

        return True

    except Exception as e:
        logger.error(f"Failed to navigate to search: {e}")
        return False


def search_documents(page, doc_type: str, start_date: str, end_date: str) -> Optional[str]:
    """
    Perform document search for a specific type and date range.

    Args:
        page: Playwright page object
        doc_type: Document type to search for
        start_date: Start date in MM/DD/YYYY format
        end_date: End date in MM/DD/YYYY format

    Returns:
        Results page HTML or None if search failed
    """
    try:
        logger.info(f"Searching for '{doc_type}' from {start_date} to {end_date}")

        # Fill in document type
        # The field uses autocomplete, so we need to type and select
        doc_field = page.locator("#field_selfservice_documentTypes")
        doc_field.click()
        time.sleep(0.5)
        doc_field.fill(doc_type)
        time.sleep(1)

        # Wait for autocomplete list to appear and click the matching item
        try:
            # Find the exact match in the autocomplete list
            autocomplete_item = page.locator(f"#field_selfservice_documentTypes-aclist li:has-text('{doc_type}')").first
            autocomplete_item.click()
            time.sleep(0.5)
        except:
            logger.warning(f"Could not select from autocomplete for '{doc_type}'")
            # Try pressing enter instead
            doc_field.press("Enter")
            time.sleep(0.5)

        # Fill in date range
        start_date_field = page.locator("#field_RecordingDateID_DOT_StartDate")
        end_date_field = page.locator("#field_RecordingDateID_DOT_EndDate")

        start_date_field.fill(start_date)
        end_date_field.fill(end_date)
        time.sleep(0.5)

        # Submit the search
        # The Tyler portal uses a form submission, not simple navigation
        # Try clicking the button and waiting longer for any navigation/response
        search_button = page.locator("#searchButton")
        search_button.click()

        # Wait for any navigation or AJAX response
        # The page might use AJAX or might navigate
        time.sleep(5)  # Give it time to respond

        # Check if URL changed
        current_url = page.url
        logger.info(f"Current URL after search: {current_url}")

        # If we're still on search page, the results might be loaded via AJAX
        # Or we need to navigate manually to results URL
        if 'search/DOCSEARCH' in current_url:
            logger.info("Still on search page, trying manual navigation to results...")
            page.goto("https://blainecountyid-web.tylerhost.net/web/searchResults/DOCSEARCH278S3")
            page.wait_for_load_state("networkidle")
            time.sleep(3)

        # Get results HTML
        results_html = page.content()

        return results_html

    except Exception as e:
        logger.error(f"Search failed for '{doc_type}': {e}")
        return None


def parse_search_results(html: str, doc_type: str) -> List[dict]:
    """
    Parse search results HTML to extract document records.

    Tyler portal displays results as a list of divs, not a table.
    Each result has document number, date, type, grantor, grantee, legal description, notes.

    Args:
        html: Results page HTML
        doc_type: Document type that was searched

    Returns:
        List of document record dictionaries
    """
    soup = BeautifulSoup(html, 'html.parser')
    records = []

    # Check for results count
    results_header = soup.find(text=lambda t: t and 'Total Results' in t)
    if results_header:
        logger.info(f"Results header: {results_header.strip()}")

    # Tyler portal uses a specific structure - look for document number patterns
    # Document numbers appear as links or text like "704453"
    # Each result block contains grantor, grantee, notes, etc.

    # Find all result items - they appear to be in divs or list items
    # Look for elements containing document numbers (6-7 digits)
    import re

    # Find all text nodes that look like document numbers
    doc_number_pattern = re.compile(r'\b\d{6,7}\b')

    # Look for structured result blocks
    # The results appear to have a pattern: doc_number • date time • doc_type
    result_blocks = soup.find_all(text=re.compile(r'\d{6,7}\s*•\s*\d{2}/\d{2}/\d{4}'))

    if result_blocks:
        logger.info(f"Found {len(result_blocks)} result blocks")

        for block_text in result_blocks:
            # Parse the header line: "704453 • 01/25/2024 01:54 PM • ABSTRACT JUDGMENT"
            parts = block_text.split('•')
            if len(parts) >= 3:
                doc_number = parts[0].strip()
                date_time = parts[1].strip()
                block_doc_type = parts[2].strip() if len(parts) > 2 else doc_type

                # Find the parent element to get grantor/grantee/notes
                parent = block_text.find_parent()
                if parent:
                    # Look for grantor/grantee in sibling or child elements
                    grantor_elem = parent.find_next(text=re.compile(r'Grantor', re.I))
                    grantee_elem = parent.find_next(text=re.compile(r'Grantee', re.I))
                    notes_elem = parent.find_next(text=re.compile(r'Notes', re.I))

                    grantor = None
                    grantee = None
                    notes = None

                    if grantor_elem:
                        # Get text after "Grantor"
                        grantor_parent = grantor_elem.find_parent()
                        if grantor_parent:
                            # Try to find the next sibling or element with the actual name
                            next_elem = grantor_parent.find_next_sibling()
                            if next_elem:
                                grantor = next_elem.get_text().strip()

                    if grantee_elem:
                        grantee_parent = grantee_elem.find_parent()
                        if grantee_parent:
                            next_elem = grantee_parent.find_next_sibling()
                            if next_elem:
                                grantee = next_elem.get_text().strip()

                    if notes_elem:
                        notes_parent = notes_elem.find_parent()
                        if notes_parent:
                            next_elem = notes_parent.find_next_sibling()
                            if next_elem:
                                notes = next_elem.get_text().strip()

                    record = {
                        'document_number': doc_number,
                        'recording_date': date_time,
                        'document_type': block_doc_type,
                        'grantor': grantor,
                        'grantee': grantee,
                        'notes': notes,
                    }
                    records.append(record)

    if len(records) == 0:
        # Fallback: save HTML for manual inspection
        debug_file = Path('data/exports/search_results_debug.html')
        with open(debug_file, 'w') as f:
            f.write(html)
        logger.warning(f"Could not parse results. Saved HTML to {debug_file}")

        # Check if there's a "no results" message
        if 'no results' in html.lower() or '0 Total Results' in html:
            logger.info(f"No results found for '{doc_type}'")

    return records


def main():
    parser = argparse.ArgumentParser(
        description='Scrape distress documents from Tyler Technologies recorder portal'
    )
    parser.add_argument(
        '--days-back',
        type=int,
        default=730,  # 2 years
        help='Number of days to look back (default: 730 = 2 years)'
    )
    parser.add_argument(
        '--doc-types',
        nargs='+',
        default=PRIORITY_DOC_TYPES,
        help=f'Document types to search (default: {len(PRIORITY_DOC_TYPES)} priority types)'
    )
    parser.add_argument(
        '--headless',
        action='store_true',
        default=True,
        help='Run browser in headless mode (default: True)'
    )

    args = parser.parse_args()

    # Calculate date range
    end_date = datetime.now()
    start_date = end_date - timedelta(days=args.days_back)

    start_date_str = start_date.strftime("%m/%d/%Y")
    end_date_str = end_date.strftime("%m/%d/%Y")

    logger.info(f"Scraping documents from {start_date_str} to {end_date_str}")
    logger.info(f"Document types to search: {len(args.doc_types)}")

    all_records = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=args.headless)
            page = browser.new_page()

            # Navigate to search page
            if not navigate_to_search(page):
                logger.error("Failed to navigate to search page")
                return 1

            # Search for each document type
            for doc_type in args.doc_types:
                logger.info(f"\n{'='*80}")
                logger.info(f"Processing: {doc_type}")
                logger.info(f"{'='*80}")

                results_html = search_documents(page, doc_type, start_date_str, end_date_str)

                if results_html:
                    records = parse_search_results(results_html, doc_type)
                    logger.info(f"Extracted {len(records)} records for '{doc_type}'")
                    all_records.extend(records)

                    # Be polite - don't hammer the server
                    time.sleep(2)

                # Navigate back to search page for next query
                if not navigate_to_search(page):
                    logger.warning("Could not return to search page")
                    break

            browser.close()

        logger.info(f"\n{'='*80}")
        logger.info(f"SCRAPING COMPLETE")
        logger.info(f"{'='*80}")
        logger.info(f"Total records extracted: {len(all_records)}")

        # TODO: Save to database
        # For now, save to JSON
        import json
        output_file = Path('data/exports/tyler_documents.json')
        with open(output_file, 'w') as f:
            json.dump(all_records, f, indent=2)
        logger.info(f"Saved to: {output_file}")

        return 0

    except Exception as e:
        logger.error(f"FAILED: {e}", exc_info=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
