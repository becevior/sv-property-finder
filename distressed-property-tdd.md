# Blaine County Distressed Property Finder
## Scrappy MVP Technical Design Doc

**Version:** 2.0 (MVP)  
**Target ZIP Codes:** 83333 (Hailey), 83340 (Ketchum), 83353 (Sun Valley), 83354 (Sun Valley)  
**Last Updated:** January 2026

---

## 1. Overview

A local-first Python script that aggregates property data from Blaine County public records, applies distress signal scoring, and outputs a ranked list with optional map visualization. Designed to run as a cron job on your local machine.

**Stack:** Python 3.11+, SQLite (or MySQL), BeautifulSoup/Playwright for scraping, Leaflet/Folium for maps

---

## 2. Data Source Feasibility Assessment

### CRITICAL: What We Can Actually Get

| Source | Accessibility | Method | Feasibility | Notes |
|--------|--------------|--------|-------------|-------|
| **GIS Parcel Data** | ✅ HIGH | FTP Download | **BEST OPTION** | County provides bulk shapefile/GDB via SharePoint. Email bcgis@co.blaine.id.us for access. Requires Microsoft account + data agreement. |
| **Tax Status** | ⚠️ MEDIUM | Scrape | Possible but tedious | enoticesonline.com/BLA requires parcel ID lookup one-by-one. No bulk export. |
| **Recorded Documents** | ✅ HIGH | Scrape | **GOOD** | Tyler Technologies portal at blainecountyid-web.tylerhost.net has searchable indexes. Can search by date range, document type (lis pendens, NOD, etc.) |
| **Court Records** | ⚠️ MEDIUM | Scrape | Limited | mycourts.idaho.gov is searchable but no API. Can search by party name. Would need to cross-reference owner names. |
| **Code Violations** | ❌ LOW | FOIA | Manual only | No online database. Would need to file public records request. |

---

## 3. Recommended Approach: Phased Build

### Phase 1: Property Base (Week 1)
**Get the foundation: all parcels in target ZIPs**

1. **Email bcgis@co.blaine.id.us** requesting GIS data access
   - They use Microsoft SharePoint for downloads
   - Sign their data agreement
   - Download parcel shapefile with attributes

2. **What you'll get from GIS data:**
   - Parcel ID (the key to everything)
   - Property address
   - Owner name
   - Owner mailing address (crucial for absentee detection)
   - Assessed value
   - Property type
   - Lat/long coordinates (for mapping!)

3. **Initial processing:**
```python
import geopandas as gpd
import sqlite3

# Load shapefile
parcels = gpd.read_file('BlaineParcels.shp')

# Filter to target ZIPs
target_zips = ['83333', '83340', '83353', '83354']
filtered = parcels[parcels['ZIP'].isin(target_zips)]

# Detect absentee owners
def is_absentee(row):
    prop_state = 'ID'  # Property is in Idaho
    mail_state = row.get('MAIL_STATE', 'ID')
    return mail_state != prop_state

filtered['is_absentee'] = filtered.apply(is_absentee, axis=1)
filtered['owner_location'] = filtered['MAIL_STATE'].apply(
    lambda x: 'out-of-state' if x != 'ID' else 'in-state'
)

# Save to SQLite
conn = sqlite3.connect('blaine_properties.db')
filtered.to_sql('properties', conn, if_exists='replace')
```

**Estimated parcel count:** ~24,000 total in county, maybe 8,000-12,000 in target ZIPs

---

### Phase 2: Recorded Documents - Liens & Lis Pendens (Week 2)
**Find pre-foreclosures and distressed recordings**

The Tyler Technologies portal is scrapable: `https://blainecountyid-web.tylerhost.net/web/`

**Target document types:**
- Lis Pendens (pre-foreclosure notice)
- Notice of Default
- Notice of Trustee Sale
- Tax Lien
- Mechanics Lien
- Judgment

```python
from playwright.sync_api import sync_playwright
from datetime import datetime, timedelta

class RecorderScraper:
    """
    Scrapes Blaine County Recorder's Office Tyler portal.
    Rate limit: 2-3 seconds between requests
    """
    
    BASE_URL = "https://blainecountyid-web.tylerhost.net/web"
    
    def __init__(self):
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=True)
        self.page = self.browser.new_page()
        
    def accept_disclaimer(self):
        """Must accept disclaimer on first visit"""
        self.page.goto(self.BASE_URL)
        self.page.click("text=I Accept")
        
    def search_by_date_range(self, doc_type: str, start_date: str, end_date: str):
        """
        Search for documents by type and date range.
        doc_type: 'LIS PENDENS', 'NOTICE OF DEFAULT', etc.
        """
        # Navigate to search
        # Fill in document type
        # Set date range
        # Parse results table
        # Return list of {doc_number, date, grantor, grantee, ...}
        pass
    
    def search_by_name(self, name: str):
        """Search all documents for a party name"""
        pass
```

**Key insight:** You can search by document type + date range. Run this weekly for new filings.

---

### Phase 3: Tax Delinquency (Week 2-3)
**Identify properties with unpaid taxes**

The enoticesonline.com portal is trickier - requires parcel ID lookup.

**Option A: Batch lookup (slow but works)**
```python
import requests
import time

def check_tax_status(parcel_id: str) -> dict:
    """
    Query enoticesonline.com for a single parcel.
    Format: RP1M0012345678
    """
    # This will require reverse-engineering their form submission
    # They use JavaScript, so may need Playwright
    
    url = "https://enoticesonline.com/BLA"
    # Submit parcel ID, parse response
    time.sleep(2)  # Be nice to their server
    
    return {
        'parcel_id': parcel_id,
        'amount_due': 0,
        'is_delinquent': False,
        'delinquent_days': 0
    }

# Process all parcels (will take hours for 10k+ parcels)
# Consider: only check parcels with other signals first
```

**Option B: Prioritized checking**
- First, check parcels that already have other signals (lis pendens, absentee)
- Then, check high-value properties
- Batch over multiple days to avoid hammering their server

**Option C: FOIA Request**
- Request bulk delinquent tax list from Treasurer's office
- They may provide a spreadsheet of all delinquent accounts
- This is actually the cleanest approach if they'll do it

---

### Phase 4: Court Records (Week 3)
**Find probate and divorce cases**

The Idaho Court Portal (mycourts.idaho.gov) can be searched but requires careful scraping.

**Strategy:**
1. Extract all unique owner names from property database
2. Search each name in court portal
3. Look for case types: Probate (A6), Divorce (B1A, B1B)
4. Match back to properties

```python
def search_court_by_name(owner_name: str) -> list:
    """
    Search mycourts.idaho.gov for cases involving this party.
    Returns list of cases with type, status, filing date.
    
    IMPORTANT: This site may block automated access.
    May need to throttle heavily or do manual checks.
    """
    # The portal uses a session/cookie system
    # You'll need to:
    # 1. Start session
    # 2. Navigate to Blaine County (county code 29)
    # 3. Search by party name
    # 4. Parse results
    pass
```

**Realistic assessment:** This is the hardest source to automate. Consider:
- Manual spot-checks for high-priority properties
- Weekly manual review of new probate filings
- Focus effort on recorder documents instead (more reliable)

---

## 4. Simplified Scoring

Given data limitations, use what we can reliably get:

```python
SIGNAL_WEIGHTS = {
    # From GIS/Property Data (always available)
    'absentee_out_of_state': 10,
    'absentee_out_of_country': 15,
    'long_ownership': 5,        # 10+ years same owner
    
    # From Recorder Documents (scrapable)
    'lis_pendens': 35,
    'notice_of_default': 35,
    'trustee_sale_notice': 40,
    'tax_lien': 25,
    'mechanics_lien': 15,
    'judgment_lien': 20,
    'multiple_liens': 10,       # Bonus for 2+ liens
    
    # From Tax Records (if we can get it)
    'tax_delinquent_current': 15,
    'tax_delinquent_extended': 25,  # 6+ months
    
    # From Court Records (manual/limited)
    'probate_filing': 30,
    'divorce_filing': 20,
}

def calculate_score(property_data: dict, signals: list) -> dict:
    """
    Calculate distress score from detected signals.
    """
    raw_score = sum(SIGNAL_WEIGHTS.get(s, 0) for s in signals)
    
    # Normalize to 0-100
    normalized = min(100, raw_score)
    
    # Tier classification
    if normalized >= 50:
        tier = 'HOT'
    elif normalized >= 25:
        tier = 'WARM'
    elif normalized >= 10:
        tier = 'MONITOR'
    else:
        tier = 'LOW'
    
    return {
        'score': normalized,
        'tier': tier,
        'signals': signals,
        'signal_count': len(signals)
    }
```

---

## 5. Database Schema (SQLite)

```sql
-- Core property data (from GIS)
CREATE TABLE properties (
    parcel_id TEXT PRIMARY KEY,
    property_address TEXT,
    city TEXT,
    zip_code TEXT,
    owner_name TEXT,
    owner_mailing_address TEXT,
    owner_mailing_city TEXT,
    owner_mailing_state TEXT,
    owner_mailing_zip TEXT,
    assessed_value REAL,
    property_type TEXT,
    latitude REAL,
    longitude REAL,
    is_absentee INTEGER,
    owner_location TEXT,  -- 'in-state', 'out-of-state', 'out-of-country'
    imported_at TEXT
);

-- Recorded documents (from Tyler portal scrape)
CREATE TABLE recorded_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    parcel_id TEXT,
    document_number TEXT,
    document_type TEXT,  -- 'LIS_PENDENS', 'NOTICE_OF_DEFAULT', etc.
    recording_date TEXT,
    grantor TEXT,
    grantee TEXT,
    scraped_at TEXT,
    FOREIGN KEY (parcel_id) REFERENCES properties(parcel_id)
);

-- Tax status (from enoticesonline or FOIA)
CREATE TABLE tax_status (
    parcel_id TEXT PRIMARY KEY,
    tax_year INTEGER,
    amount_due REAL,
    amount_paid REAL,
    is_delinquent INTEGER,
    delinquent_days INTEGER,
    checked_at TEXT,
    FOREIGN KEY (parcel_id) REFERENCES properties(parcel_id)
);

-- Court cases (manual entry or limited scrape)
CREATE TABLE court_cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    parcel_id TEXT,
    case_number TEXT,
    case_type TEXT,  -- 'probate', 'divorce'
    filing_date TEXT,
    party_name TEXT,
    added_at TEXT,
    FOREIGN KEY (parcel_id) REFERENCES properties(parcel_id)
);

-- Computed scores (regenerated on each run)
CREATE TABLE property_scores (
    parcel_id TEXT PRIMARY KEY,
    distress_score REAL,
    tier TEXT,
    signal_count INTEGER,
    signals TEXT,  -- JSON array
    calculated_at TEXT,
    FOREIGN KEY (parcel_id) REFERENCES properties(parcel_id)
);

-- Indexes
CREATE INDEX idx_props_zip ON properties(zip_code);
CREATE INDEX idx_props_absentee ON properties(is_absentee);
CREATE INDEX idx_docs_type ON recorded_documents(document_type);
CREATE INDEX idx_scores_tier ON property_scores(tier);
```

---

## 6. Map Visualization (Nice-to-Have)

Using Folium to generate an interactive HTML map:

```python
import folium
from folium.plugins import MarkerCluster
import sqlite3
import json

def generate_distress_map(db_path: str, output_path: str = 'distress_map.html'):
    """
    Generate interactive map with color-coded markers by distress tier.
    """
    conn = sqlite3.connect(db_path)
    
    # Query scored properties with coordinates
    query = """
        SELECT p.parcel_id, p.property_address, p.latitude, p.longitude,
               p.owner_name, p.assessed_value, p.is_absentee,
               s.distress_score, s.tier, s.signals
        FROM properties p
        JOIN property_scores s ON p.parcel_id = s.parcel_id
        WHERE p.latitude IS NOT NULL 
          AND s.tier IN ('HOT', 'WARM')
        ORDER BY s.distress_score DESC
    """
    
    cursor = conn.execute(query)
    properties = cursor.fetchall()
    
    # Center map on Blaine County
    m = folium.Map(
        location=[43.4, -114.3],  # Approximate center
        zoom_start=10,
        tiles='cartodbpositron'
    )
    
    # Color by tier
    tier_colors = {
        'HOT': 'red',
        'WARM': 'orange',
        'MONITOR': 'yellow',
        'LOW': 'gray'
    }
    
    # Add markers
    marker_cluster = MarkerCluster().add_to(m)
    
    for prop in properties:
        parcel_id, address, lat, lng, owner, value, absentee, score, tier, signals = prop
        
        popup_html = f"""
        <b>{address}</b><br>
        Owner: {owner}<br>
        Value: ${value:,.0f}<br>
        Score: {score}<br>
        Tier: {tier}<br>
        Signals: {signals}<br>
        <a href="https://maps.co.blaine.id.us/parcelsearch/?parcel={parcel_id}" target="_blank">
            View Parcel
        </a>
        """
        
        folium.CircleMarker(
            location=[lat, lng],
            radius=8 if tier == 'HOT' else 5,
            color=tier_colors[tier],
            fill=True,
            fillOpacity=0.7,
            popup=folium.Popup(popup_html, max_width=300)
        ).add_to(marker_cluster)
    
    m.save(output_path)
    print(f"Map saved to {output_path}")
    return m
```

---

## 7. Cron Schedule

```bash
# crontab -e

# Weekly: Full GIS data refresh (Sunday 2am)
0 2 * * 0 cd /path/to/project && python scripts/import_gis_data.py

# Daily: Scrape new recorded documents (6am)
0 6 * * * cd /path/to/project && python scripts/scrape_recorder.py

# Daily: Recalculate scores (7am)
0 7 * * * cd /path/to/project && python scripts/calculate_scores.py

# Daily: Generate hot list report (8am)
0 8 * * * cd /path/to/project && python scripts/generate_report.py

# Weekly: Update map visualization (Monday 8:30am)
30 8 * * 1 cd /path/to/project && python scripts/generate_map.py
```

---

## 9. Output: Daily Hot List

```python
def generate_hot_list(db_path: str) -> str:
    """Generate daily report of HOT properties."""
    
    conn = sqlite3.connect(db_path)
    
    query = """
        SELECT p.parcel_id, p.property_address, p.city, p.zip_code,
               p.owner_name, p.owner_mailing_address, p.owner_mailing_city,
               p.owner_mailing_state, p.owner_mailing_zip,
               p.assessed_value,
               s.distress_score, s.tier, s.signals
        FROM properties p
        JOIN property_scores s ON p.parcel_id = s.parcel_id
        WHERE s.tier = 'HOT'
        ORDER BY s.distress_score DESC
        LIMIT 25
    """
    
    df = pd.read_sql(query, conn)
    
    # Save to CSV
    filename = f"hot_list_{datetime.now().strftime('%Y%m%d')}.csv"
    df.to_csv(filename, index=False)
    
    return filename
```

---

## 10. Project Structure

```
blaine-distressed-finder/
├── data/
│   ├── gis/                    # Downloaded shapefiles
│   ├── blaine_properties.db    # SQLite database
│   └── exports/                # Generated reports
├── scripts/
│   ├── import_gis_data.py      # Parse GIS shapefile
│   ├── scrape_recorder.py      # Tyler portal scraper
│   ├── scrape_tax.py           # enoticesonline scraper
│   ├── calculate_scores.py     # Scoring engine
│   ├── generate_report.py      # CSV/report generation
│   └── generate_map.py         # Folium map builder
├── lib/
│   ├── db.py                   # Database helpers
│   ├── scrapers/
│   │   ├── recorder.py
│   │   └── tax.py
│   └── scoring.py
├── config.py                   # API keys, paths
├── requirements.txt
└── README.md
```

---

## 11. Getting Started Checklist

- [ ] **Email bcgis@co.blaine.id.us** requesting GIS data access
- [ ] Sign data agreement, set up Microsoft account for SharePoint
- [ ] Download parcel shapefile
- [ ] Set up Python environment (`pip install -r requirements.txt`)
- [ ] Create SQLite database, import GIS data
- [ ] Test recorder portal scraping (manually first)
- [ ] Build scraper for lis pendens / NOD documents
- [ ] Calculate initial scores on absentee + recorded docs signals
- [ ] Generate first map
- [ ] (Optional) Set up skip tracing API account
- [ ] (Optional) File FOIA for delinquent tax list

---

## 12. Costs (MVP)

| Item | Cost | Frequency |
|------|------|-----------|
| GIS Data | Free | One-time + updates |
| Your machine | $0 | Already own it |
| Skip tracing (HOT tier only, ~50 leads) | $0.50 - $5 | Per batch |
| **Total** | **~$5/month** | If skip tracing |

---

## Appendix: Sample First Run

```bash
# 1. Set up environment
python -m venv venv
source venv/bin/activate
pip install geopandas pandas folium beautifulsoup4 playwright requests

# 2. Import GIS data (after download)
python scripts/import_gis_data.py --shapefile data/gis/BlaineParcels.shp

# 3. Initial absentee scoring
python scripts/calculate_scores.py

# 4. Generate map of absentee owners
python scripts/generate_map.py --tier WARM --output absentee_map.html

# 5. Check hot list
sqlite3 data/blaine_properties.db "SELECT * FROM property_scores WHERE tier='HOT' LIMIT 10"
```
