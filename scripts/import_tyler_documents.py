"""
Import Tyler portal documents to database and match to properties.

This script:
1. Loads scraped documents from JSON
2. Matches documents to properties by owner/grantee name
3. Imports to recorded_documents table
4. Reports matching statistics

Usage:
    python scripts/import_tyler_documents.py
    python scripts/import_tyler_documents.py --file custom_documents.json
"""
import argparse
import logging
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict
from difflib import SequenceMatcher

import pandas as pd

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from lib.db import init_database
import config

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def normalize_name(name: Optional[str]) -> str:
    """
    Normalize a name for matching.

    Args:
        name: Raw name string

    Returns:
        Normalized name (uppercase, no extra whitespace)
    """
    if not name:
        return ""

    # Uppercase and strip
    name = name.upper().strip()

    # Remove common suffixes
    suffixes = [' LLC', ' INC', ' CORP', ' LTD', ' LP', ' CO']
    for suffix in suffixes:
        if name.endswith(suffix):
            name = name[:-len(suffix)].strip()

    # Remove punctuation
    name = name.replace(',', '').replace('.', '').strip()

    return name


def match_name_similarity(name1: str, name2: str) -> float:
    """
    Calculate similarity ratio between two names.

    Args:
        name1: First name
        name2: Second name

    Returns:
        Similarity ratio (0.0 to 1.0)
    """
    norm1 = normalize_name(name1)
    norm2 = normalize_name(name2)

    if not norm1 or not norm2:
        return 0.0

    return SequenceMatcher(None, norm1, norm2).ratio()


def match_document_to_property(doc: Dict, properties: pd.DataFrame, threshold: float = 0.85) -> Optional[str]:
    """
    Match a document to a property by comparing grantee to owner names.

    Args:
        doc: Document dictionary with 'grantee' field
        properties: DataFrame of properties with 'owner_name' and 'parcel_id'
        threshold: Minimum similarity score to consider a match (0.0-1.0)

    Returns:
        Matched parcel_id or None if no match found
    """
    grantee = doc.get('grantee', '')
    if not grantee:
        return None

    best_match = None
    best_score = 0.0

    for _, prop in properties.iterrows():
        owner_name = prop['owner_name']
        if not owner_name:
            continue

        similarity = match_name_similarity(grantee, owner_name)

        if similarity > best_score:
            best_score = similarity
            best_match = prop['parcel_id']

    if best_score >= threshold:
        return best_match

    return None


def load_documents(file_path: Path) -> List[Dict]:
    """
    Load documents from JSON file.

    Args:
        file_path: Path to JSON file

    Returns:
        List of document dictionaries
    """
    logger.info(f"Loading documents from {file_path}...")

    with open(file_path, 'r') as f:
        documents = json.load(f)

    logger.info(f"Loaded {len(documents)} documents")

    return documents


def import_documents(documents: List[Dict], db, properties: pd.DataFrame) -> Dict[str, int]:
    """
    Import documents to database with property matching.

    Args:
        documents: List of document dictionaries
        db: DatabaseManager instance
        properties: DataFrame of properties for matching

    Returns:
        Statistics dictionary
    """
    logger.info(f"Importing {len(documents)} documents...")

    # Add schema if needed
    db.create_schema()

    matched_count = 0
    unmatched_count = 0
    imported_count = 0

    records = []

    for doc in documents:
        # Try to match to a property
        matched_parcel = match_document_to_property(doc, properties)

        if matched_parcel:
            matched_count += 1
        else:
            unmatched_count += 1

        # Create record
        record = {
            'document_number': doc.get('document_number'),
            'recording_date': doc.get('recording_date'),
            'document_type': doc.get('document_type'),
            'grantor': doc.get('grantor'),
            'grantee': doc.get('grantee'),
            'notes': doc.get('notes'),
            'matched_parcel_id': matched_parcel,
            'imported_at': datetime.now().isoformat()
        }

        records.append(record)

    # Convert to DataFrame and import
    df = pd.DataFrame(records)

    with db.get_connection() as conn:
        # Use 'replace' to update existing documents
        df.to_sql('recorded_documents', conn, if_exists='append', index=False)
        imported_count = len(df)

    logger.info(f"Imported {imported_count} documents")
    logger.info(f"  Matched to properties: {matched_count} ({matched_count/imported_count*100:.1f}%)")
    logger.info(f"  Unmatched: {unmatched_count} ({unmatched_count/imported_count*100:.1f}%)")

    return {
        'total': imported_count,
        'matched': matched_count,
        'unmatched': unmatched_count
    }


def main():
    parser = argparse.ArgumentParser(
        description='Import Tyler portal documents to database'
    )
    parser.add_argument(
        '--file',
        type=Path,
        default=Path('data/exports/tyler_documents.json'),
        help='Path to JSON file with documents'
    )
    parser.add_argument(
        '--match-threshold',
        type=float,
        default=0.85,
        help='Name similarity threshold for matching (0.0-1.0, default: 0.85)'
    )

    args = parser.parse_args()

    try:
        # Initialize database
        db = init_database(config.DB_PATH)

        # Load documents
        documents = load_documents(args.file)

        if not documents:
            logger.warning("No documents to import")
            return 0

        # Load properties for matching
        logger.info("Loading properties for name matching...")
        with db.get_connection() as conn:
            properties = pd.read_sql_query(
                "SELECT parcel_id, owner_name FROM properties WHERE owner_name IS NOT NULL",
                conn
            )

        logger.info(f"Loaded {len(properties)} properties for matching")

        # Import documents
        stats = import_documents(documents, db, properties)

        # Report stats
        logger.info("\n" + "="*80)
        logger.info("IMPORT COMPLETE")
        logger.info("="*80)
        logger.info(f"Total documents imported: {stats['total']}")
        logger.info(f"Matched to properties: {stats['matched']}")
        logger.info(f"Unmatched (no property link): {stats['unmatched']}")

        # Query some examples
        with db.get_connection() as conn:
            cursor = conn.execute("""
                SELECT COUNT(*) as count, document_type
                FROM recorded_documents
                GROUP BY document_type
                ORDER BY count DESC
            """)
            logger.info("\nDocuments by type:")
            for row in cursor:
                logger.info(f"  {row['document_type']}: {row['count']}")

        return 0

    except Exception as e:
        logger.error(f"FAILED: {e}", exc_info=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
