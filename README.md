# Blaine County Distressed Property Finder

A Python application that identifies potentially distressed properties in Blaine County, Idaho through analysis of public records data from the county's ArcGIS REST API.

## Phase 1: Absentee Owner Detection

Current implementation focuses on:
- Importing GIS parcel data from Blaine County ArcGIS REST API
- Detecting absentee owners (out-of-state/country)
- Calculating distress scores based on absentee signals
- Generating interactive map visualization

### Target ZIP Codes
- 83333 (Hailey)
- 83340 (Ketchum)
- 83353 (Sun Valley)
- 83354 (Sun Valley)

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

# 2. Import parcel data from API
python scripts/import_api_data.py --replace

# 3. Calculate distress scores
python scripts/calculate_scores.py

# 4. Generate interactive map
python scripts/generate_map.py

# 5. View the map
open data/exports/distress_map.html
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

## Project Structure

```
ketchum/
├── README.md                           # This file
├── requirements.txt                    # Python dependencies
├── config.py                          # Configuration settings
├── distressed-property-tdd.md         # Technical design document
├── data/
│   ├── blaine_properties.db           # SQLite database (auto-created)
│   └── exports/                       # Generated maps and reports
├── lib/
│   ├── db.py                          # Database layer
│   ├── scoring.py                     # Scoring engine
│   └── arcgis_client.py               # ArcGIS REST API client
└── scripts/
    ├── import_api_data.py             # Data import from API
    ├── calculate_scores.py            # Score calculation
    └── generate_map.py                # Map generation
```

## Database Schema

### properties
- Parcel identification and location
- Owner information and mailing address
- Assessed value and property type
- Coordinates for mapping
- Absentee flags and classifications

### property_scores
- Distress score (0-100)
- Tier classification (HOT/WARM/MONITOR/LOW)
- Detected signals
- Calculation timestamp

## Phase 1 Scoring

Current signals:
- **absentee_out_of_state**: 10 points
- **absentee_out_of_country**: 15 points

Tier thresholds:
- **HOT**: ≥50 points
- **WARM**: 25-49 points
- **MONITOR**: 10-24 points
- **LOW**: <10 points

**Note:** In Phase 1, maximum possible score is 15 (out-of-country absentee), so most properties will be in MONITOR or LOW tiers. Additional signals will be added in future phases.

## Database Queries

```bash
# Open database
sqlite3 data/blaine_properties.db

# Count by tier
SELECT tier, COUNT(*) FROM property_scores GROUP BY tier;

# Top scoring properties
SELECT p.property_address, p.owner_name, p.owner_location, s.distress_score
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
