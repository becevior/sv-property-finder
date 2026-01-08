"""
Import GIS parcel data from Blaine County ArcGIS REST API.

This script:
1. Queries the ArcGIS REST API for parcels in target ZIP codes
2. Parses mailing address fields to extract owner state
3. Detects absentee owners (mailing state != ID)
4. Classifies owner location (in-state/out-of-state/out-of-country)
5. Extracts coordinates from geometry
6. Imports data to SQLite database

Usage:
    python scripts/import_api_data.py --replace
    python scripts/import_api_data.py --zip-codes 83333 83340
"""
import argparse
import logging
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional, List

import pandas as pd

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from lib.db import init_database
from lib.arcgis_client import create_client
import config

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def detect_owner_location(mail_state: Optional[str]) -> str:
    """
    Classify owner location based on mailing state.

    Args:
        mail_state: Two-letter state code (or None/empty)

    Returns:
        'in-state', 'out-of-state', 'out-of-country', or 'unknown'
    """
    if not mail_state:
        return 'unknown'

    mail_state = mail_state.strip().upper()

    # Check if it's Idaho
    if mail_state == 'ID':
        return 'in-state'

    # Check if it's another US state
    if mail_state in config.US_STATES:
        return 'out-of-state'

    # If it's not a US state, assume out-of-country
    # (Could be Canada provinces, or foreign countries)
    if len(mail_state) == 2:  # Likely a country/province code
        return 'out-of-country'

    return 'unknown'


def fetch_parcels_from_api(client, cities: List[str]) -> List[dict]:
    """
    Fetch parcels from ArcGIS API for specified cities.

    Note: Using cities instead of ZIP codes because prop_zip field has corrupted data.

    Args:
        client: ArcGIS client instance
        cities: List of city names to query

    Returns:
        List of feature dictionaries from API
    """
    # Build WHERE clause - filter for cities AND non-null parcels
    city_list = "', '".join(cities)
    where_clause = f"prop_city IN ('{city_list}') AND parcel_num IS NOT NULL"

    logger.info(f"Querying API for cities: {cities}")
    logger.info(f"WHERE clause: {where_clause}")

    # Fetch all parcels (with pagination)
    features = client.get_all_parcels_paginated(
        where_clause=where_clause,
        fields="*",
        return_geometry=True
    )

    logger.info(f"Total features retrieved: {len(features)}")
    return features


def process_parcels(features: List[dict], client) -> pd.DataFrame:
    """
    Process parcel features: extract data, detect absentee owners, get coordinates.

    Args:
        features: List of feature dictionaries from API
        client: ArcGIS client for parsing operations

    Returns:
        DataFrame ready for database import
    """
    logger.info(f"Processing {len(features)} parcels...")

    records = []

    for idx, feature in enumerate(features):
        attrs = feature.get('attributes', {})
        geometry = feature.get('geometry')

        # Extract mailing address fields
        mail_adrs_fields = [
            attrs.get('mail_adrs1'),
            attrs.get('mail_adrs2'),
            attrs.get('mail_adrs3'),
            attrs.get('mail_adrs4'),
            attrs.get('mail_adrs5')
        ]

        # Parse state from mailing address
        mail_state = client.parse_mailing_state(mail_adrs_fields)

        # Classify owner location
        owner_location = detect_owner_location(mail_state)

        # Set absentee flag
        is_absentee = 1 if owner_location in ['out-of-state', 'out-of-country'] else 0

        # Extract coordinates
        longitude, latitude = client.extract_coordinates(geometry)

        # Combine owner names
        owner_name = attrs.get('owner1', '')
        owner2 = attrs.get('owner2', '')
        if owner2:
            owner_name = f"{owner_name} & {owner2}"

        # Combine mailing address
        owner_mailing_address = ', '.join(filter(None, mail_adrs_fields))

        # Clean property address
        prop_addr1 = attrs.get('prop_adrs1', '')
        prop_addr2 = attrs.get('prop_adrs2', '')
        property_address = f"{prop_addr1} {prop_addr2}".strip()

        # Create record
        record = {
            'parcel_id': attrs.get('parcel_num'),
            'property_address': property_address if property_address else None,
            'city': attrs.get('prop_city'),
            'zip_code': str(attrs.get('prop_zip'))[:5] if attrs.get('prop_zip') else None,  # Strip to 5 digits
            'owner_name': owner_name if owner_name else None,
            'owner_mailing_address': owner_mailing_address if owner_mailing_address else None,
            'owner_mailing_city': None,  # Not directly available in API
            'owner_mailing_state': mail_state,
            'owner_mailing_zip': None,  # Not directly available in API
            'assessed_value': attrs.get('ttl_mktval'),
            'property_type': attrs.get('prop_type'),
            'latitude': latitude,
            'longitude': longitude,
            'is_absentee': is_absentee,
            'owner_location': owner_location,
            'imported_at': datetime.now().isoformat()
        }

        records.append(record)

        # Log progress every 1000 properties
        if (idx + 1) % 1000 == 0:
            logger.info(f"  Processed {idx + 1}/{len(features)} parcels...")

    df = pd.DataFrame(records)

    # Log statistics
    total = len(df)
    absentee = df['is_absentee'].sum()
    out_of_state = (df['owner_location'] == 'out-of-state').sum()
    out_of_country = (df['owner_location'] == 'out-of-country').sum()
    unknown = (df['owner_location'] == 'unknown').sum()

    logger.info("Processing complete:")
    logger.info(f"  Total parcels: {total}")
    logger.info(f"  Absentee owners: {absentee} ({absentee/total*100:.1f}%)")
    logger.info(f"    Out-of-state: {out_of_state}")
    logger.info(f"    Out-of-country: {out_of_country}")
    logger.info(f"  Unknown location: {unknown}")

    # Log ZIP distribution
    zip_counts = df['zip_code'].value_counts()
    for zip_code, count in zip_counts.items():
        logger.info(f"  ZIP {zip_code}: {count} parcels")

    return df


def import_to_database(df: pd.DataFrame, replace: bool = False):
    """
    Import processed parcel data to SQLite database.

    Args:
        df: Processed parcel DataFrame
        replace: If True, replace existing data; if False, append
    """
    # Initialize database
    db = init_database(config.DB_PATH)

    if_exists = 'replace' if replace else 'append'

    logger.info(f"Importing {len(df)} records to database...")

    with db.get_connection() as conn:
        df.to_sql('properties', conn, if_exists=if_exists, index=False)

    logger.info("Import complete!")

    # Verify
    count = db.get_property_count()
    logger.info(f"Total properties in database: {count}")


def main():
    parser = argparse.ArgumentParser(
        description='Import parcel data from Blaine County ArcGIS REST API'
    )
    parser.add_argument(
        '--replace',
        action='store_true',
        help='Replace existing data instead of appending'
    )
    parser.add_argument(
        '--cities',
        nargs='+',
        default=config.TARGET_CITIES,
        help=f'Cities to import (default: {config.TARGET_CITIES})'
    )

    args = parser.parse_args()

    try:
        # Create API client
        client = create_client()

        # Fetch parcels
        features = fetch_parcels_from_api(client, args.cities)

        if not features:
            logger.error("No parcels found!")
            return 1

        # Process parcels
        df = process_parcels(features, client)

        # Import to database
        import_to_database(df, replace=args.replace)

        logger.info("SUCCESS: API data import complete!")
        return 0

    except Exception as e:
        logger.error(f"FAILED: {e}", exc_info=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
