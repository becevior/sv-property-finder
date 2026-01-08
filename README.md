# Sun Valley Property Finder

A Python application that analyzes property data in Blaine County, Idaho (Sun Valley/Ketchum area) by aggregating public records from multiple sources including GIS data, recorder's office documents, and ownership patterns.

## Overview

This tool combines data from Blaine County's ArcGIS REST API and Tyler Technologies recorder portal to provide comprehensive property analysis with:
- **Phase 1**: Absentee owner detection (out-of-state/country analysis)
- **Phase 2**: Recorded documents (liens, foreclosures, notices of default)
- **Phase 3**: Entity ownership analysis (LLC/Trust sophistication indicators)

### Target Areas
- 83333 (Hailey)
- 83340 (Ketchum)
- 83353 (Sun Valley)
- 83354 (Sun Valley)

## Key Findings

Based on analysis of **11,943 properties** in Blaine County:

### Ownership Patterns
- **Entity Ownership**: 44.8% (5,350 properties)
  - LLC: 17.3% (2,063 properties)
  - Trust/Trustee: 26.0% (3,107 properties)
  - Corporation: 1.8% (216 properties)
- **Individual Ownership**: 55.2% (6,593 properties)

### Geographic Distribution
- Properties analyzed across Hailey, Ketchum, and Sun Valley
- Absentee ownership common in resort areas (out-of-state vacation homes)

### Recorded Documents (Phase 2)
- **107 recorded documents** scraped from Tyler portal
  - 41 Lis Pendens
  - 44 Notices of Default
  - 21 Federal Tax Liens
  - 1 Foreclosure
- **16 documents matched** to properties in database (15% match rate)

### Score Distribution
- **HOT Tier** (≥50 pts): 0 properties
- **WARM Tier** (25-49 pts): 5 properties
- **MONITOR Tier** (10-24 pts): 3,532 properties (29.6%)
- **LOW Tier** (<10 pts): 8,406 properties (70.4%)
- **Score Range**: 0-40 points

## Setup

### 1. Prerequisites
- Python 3.11 or higher
- pip package manager
- Internet connection (for API access)

### 2. Install Dependencies

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install packages
pip install -r requirements.txt
```

### 3. Data Source

This project uses the **Blaine County ArcGIS REST API** - no data download or agreement required!

**API Endpoint:**
```
https://maps.co.blaine.id.us/server/rest/services/Parcel_Information_Service_V2/MapServer/5
```

**Available Data:**
- Owner names and mailing addresses
- Property addresses and assessed values
- Parcel IDs and coordinates
- 49 total parcel attributes

## Usage

### Quick Start

```bash
# 1. Activate virtual environment
source venv/bin/activate

# 2. Import parcel data from ArcGIS API
python scripts/import_api_data.py --replace

# 3. (Optional) Scrape recorded documents from Tyler portal
python scripts/scrape_tyler_documents.py --days-back 730
python scripts/import_tyler_documents.py

# 4. Calculate property scores
python scripts/calculate_scores.py

# 5. Generate interactive map with filters
python scripts/generate_map.py

# 6. View the map
open data/exports/property_map.html
```

### Detailed Usage

#### Import Data

```bash
# Import all target ZIP codes
python scripts/import_api_data.py --replace

# Import specific ZIP codes only
python scripts/import_api_data.py --zip-codes 83333 83340
```

#### Calculate Scores

```bash
# Score all properties
python scripts/calculate_scores.py

# Score a single parcel
python scripts/calculate_scores.py --parcel-id RP1234567890
```

#### Generate Maps

```bash
# All properties
python scripts/generate_map.py

# Only MONITOR tier properties
python scripts/generate_map.py --tier MONITOR

# Properties with minimum score threshold
python scripts/generate_map.py --min-score 10

# Custom output file
python scripts/generate_map.py --output my_map.html
```

## Features

### Interactive Map
- **Tier Filtering**: Toggle visibility of HOT/WARM/MONITOR/LOW properties
- **Color-Coded Clusters**: Cluster bubbles match tier colors (red/orange/yellow/gray)
- **Rich Popups**: Click any property to see:
  - Address (links to Google Maps)
  - Owner information
  - Assessed value
  - Property score and tier
  - Detected signals
  - Recorded documents with search links
  - County parcel viewer link

### Table View
- Sortable columns (score, tier, address, owner, value)
- Document links for properties with recorded liens
- Searchable by owner name
- Export-ready data

### Data Analysis
- SQLite database for efficient querying
- Fuzzy name matching for document-to-property linking
- Entity type detection (LLC/Trust/Corp)
- Multi-property owner tracking

## Project Structure

```
sv-property-finder/
├── README.md                           # This file
├── requirements.txt                    # Python dependencies
├── config.py                          # Configuration settings
├── distressed-property-tdd.md         # Technical design document
├── data/                              # Generated data (excluded from git)
│   ├── blaine_properties.db           # SQLite database (auto-created)
│   └── exports/                       # Generated maps and reports
├── lib/
│   ├── db.py                          # Database layer
│   ├── scoring.py                     # Scoring engine (3-phase signals)
│   └── arcgis_client.py               # ArcGIS REST API client
└── scripts/
    ├── import_api_data.py             # Import parcel data from ArcGIS
    ├── scrape_tyler_documents.py      # Scrape recorder documents
    ├── import_tyler_documents.py      # Import and match documents
    ├── calculate_scores.py            # Calculate property scores
    └── generate_map.py                # Generate interactive map
```

## Database Schema

### properties
- Parcel identification and location
- Owner information and mailing address
- Assessed value and property type
- Coordinates for mapping
- Absentee flags and classifications

### property_scores
- Property score (0-100)
- Tier classification (HOT/WARM/MONITOR/LOW)
- Detected signals
- Calculation timestamp

## Scoring System

### Phase 1: Absentee Owner Signals
- **absentee_out_of_state**: +10 points
- **absentee_out_of_country**: +15 points

### Phase 2: Recorded Documents
- **lis_pendens**: +40 points (strong foreclosure signal)
- **notice_of_default**: +35 points
- **foreclosure**: +50 points
- **federal_tax_lien**: +25 points
- **state_tax_lien**: +20 points
- **county_lien**: +15 points
- **judgment**: +20 points
- **mechanics_lien**: +15 points

**Negative Signals** (problems resolved):
- **lis_pendens_release**: -20 points
- **notice_of_default_rescission**: -18 points
- **tax_lien_release**: -10 points
- **judgment_satisfaction**: -10 points

### Phase 3: Entity Ownership Signals
**Stability Indicators** (reduce score):
- **trust_in_state_no_liens**: -5 points (estate planning, stable)
- **llc_single_property_no_liens**: -3 points (asset protection)

**Opportunity Indicators** (increase score):
- **entity_with_liens**: +5 points (business challenges)
- **llc_multi_property_with_liens**: +8 points (overleveraged investor)

### Tier Thresholds
- **HOT**: ≥50 points
- **WARM**: 25-49 points
- **MONITOR**: 10-24 points
- **LOW**: <10 points

## Database Queries

```bash
# Open database
sqlite3 data/blaine_properties.db

# Count by tier
SELECT tier, COUNT(*) FROM property_scores GROUP BY tier;

# Top scoring properties
SELECT p.property_address, p.owner_name, p.owner_location, s.distress_score AS property_score
FROM properties p JOIN property_scores s ON p.parcel_id = s.parcel_id
ORDER BY s.distress_score DESC LIMIT 20;

# Absentee statistics
SELECT owner_location, COUNT(*) FROM properties GROUP BY owner_location;

# High-value out-of-state properties
SELECT property_address, owner_name, assessed_value
FROM properties
WHERE owner_location = 'out-of-state' AND assessed_value > 1000000
ORDER BY assessed_value DESC;
```

## Future Phases

**Phase 2: Recorded Documents**
- Scrape liens, lis pendens, notices of default
- Add 25-40 points per signal

**Phase 3: Tax Delinquency**
- Identify properties with unpaid taxes
- Add 15-25 points per signal

**Phase 4: Court Records**
- Track probate and divorce cases
- Add 20-30 points per signal

## Data Sources

- **Blaine County ArcGIS REST API**: https://maps.co.blaine.id.us/server/rest/services/Parcel_Information_Service_V2/MapServer/5
- **County Parcel Viewer**: https://maps.co.blaine.id.us/parcelsearch/
- **GIS Services**: https://www.co.blaine.id.us/242/GIS-Mapping-Services

## License

For personal use only. Parcel data subject to Blaine County terms of use.

## Contact

For questions about Blaine County GIS data:
- Email: bcgis@co.blaine.id.us
- Phone: 208-788-5560
- Address: 219 South 1st Avenue, Suite 209, Hailey, ID 83333
