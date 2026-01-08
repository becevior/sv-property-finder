"""
Configuration settings for Blaine County Distressed Property Finder
"""
import os
from pathlib import Path

# Project root directory
PROJECT_ROOT = Path(__file__).parent.absolute()

# Data directories
DATA_DIR = PROJECT_ROOT / 'data'
EXPORTS_DIR = DATA_DIR / 'exports'

# Database
DB_PATH = DATA_DIR / 'blaine_properties.db'

# Target ZIP codes (reference)
TARGET_ZIPS = ['83333', '83340', '83353', '83354']

# Target cities (API uses these since prop_zip is corrupted)
TARGET_CITIES = ['HAILEY', 'KETCHUM', 'SUN VALLEY']

# ArcGIS REST API Configuration
ARCGIS_SERVICE_URL = "https://maps.co.blaine.id.us/server/rest/services/Parcel_Information_Service_V2/MapServer/5"
ARCGIS_QUERY_ENDPOINT = f"{ARCGIS_SERVICE_URL}/query"

# API Request Settings
API_MAX_RECORDS_PER_REQUEST = 2000  # ArcGIS limit
API_TIMEOUT = 30  # seconds
API_RETRY_ATTEMPTS = 3
API_RETRY_DELAY = 2  # seconds

# API Field Mapping (from ArcGIS to our database schema)
API_FIELD_MAPPING = {
    'parcel_id': 'parcel_num',
    'owner_name': 'owner1',              # Primary owner
    'owner_name_2': 'owner2',            # Secondary owner
    'mail_address_1': 'mail_adrs1',      # Mailing address lines
    'mail_address_2': 'mail_adrs2',
    'mail_address_3': 'mail_adrs3',
    'mail_address_4': 'mail_adrs4',
    'mail_address_5': 'mail_adrs5',
    'property_address_1': 'prop_adrs1',
    'property_address_2': 'prop_adrs2',
    'property_city': 'prop_city',
    'property_state': 'prop_state',
    'property_zip': 'prop_zip',
    'assessed_value': 'ttl_mktval',      # Total market value
    'taxable_value': 'taxbl_val',
    'property_type': 'prop_type',
}

# Scoring configuration
SIGNAL_WEIGHTS = {
    # Phase 1: Absentee owner signals
    'absentee_out_of_state': 10,
    'absentee_out_of_country': 15,

    # Phase 2: Recorded documents (Tyler portal)
    'lis_pendens': 40,                    # Strong foreclosure signal
    'notice_of_default': 35,               # Mortgage default
    'foreclosure': 50,                     # Active foreclosure
    'federal_tax_lien': 25,                # IRS lien
    'state_tax_lien': 20,                  # State tax lien
    'county_lien': 15,                     # Local lien
    'judgment': 20,                        # Court judgment
    'mechanics_lien': 15,                  # Contractor lien

    # Negative signals (subtract points - problem resolved)
    'lis_pendens_release': -20,            # Foreclosure resolved
    'notice_of_default_rescission': -18,   # Default cured
    'tax_lien_release': -10,               # Lien paid off
    'judgment_satisfaction': -10,          # Judgment satisfied

    # Phase 3: Entity ownership signals
    # Negative signals (stability indicators)
    'trust_in_state_no_liens': -5,         # Estate planning, stable ownership
    'llc_single_property_no_liens': -3,    # Simple asset protection

    # Positive signals (opportunity indicators)
    'entity_with_liens': 5,                # Business distress (not personal crisis)
    'llc_multi_property_with_liens': 8,    # Overleveraged investor, portfolio risk
}

# Tier thresholds
TIER_THRESHOLDS = {
    'HOT': 50,      # >= 50 points
    'WARM': 25,     # >= 25 points
    'MONITOR': 10,  # >= 10 points
    'LOW': 0,       # < 10 points
}

# Map configuration
MAP_CENTER = [43.4, -114.3]  # Blaine County center (lat, lon)
MAP_ZOOM = 10
MAP_TILES = 'cartodbpositron'  # Clean, minimal basemap

# Map marker colors by tier
TIER_COLORS = {
    'HOT': 'red',
    'WARM': 'orange',
    'MONITOR': 'yellow',
    'LOW': 'gray'
}

# County parcel viewer URL template
PARCEL_VIEWER_URL = "https://maps.co.blaine.id.us/blaine/assesinfo.php?rp={parcel_id}"

# US states for validation
US_STATES = {
    'AL', 'AK', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'FL', 'GA',
    'HI', 'ID', 'IL', 'IN', 'IA', 'KS', 'KY', 'LA', 'ME', 'MD',
    'MA', 'MI', 'MN', 'MS', 'MO', 'MT', 'NE', 'NV', 'NH', 'NJ',
    'NM', 'NY', 'NC', 'ND', 'OH', 'OK', 'OR', 'PA', 'RI', 'SC',
    'SD', 'TN', 'TX', 'UT', 'VT', 'VA', 'WA', 'WV', 'WI', 'WY', 'DC'
}

# Ensure directories exist
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
