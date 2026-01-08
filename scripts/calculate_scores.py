"""
Calculate distress scores for all properties.

This script:
1. Loads all properties from database
2. Detects distress signals for each property
3. Calculates scores and tier classifications
4. Updates property_scores table

Usage:
    python scripts/calculate_scores.py
    python scripts/calculate_scores.py --parcel-id RP123456789
"""
import argparse
import logging
import sys
from pathlib import Path

import pandas as pd

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from lib.db import init_database
from lib.scoring import calculate_property_score
import config

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def calculate_all_scores(parcel_id: str = None):
    """
    Calculate scores for all properties (or a specific parcel).

    Args:
        parcel_id: If provided, only score this parcel
    """
    # Initialize database
    db = init_database(config.DB_PATH)

    # Load properties
    logger.info("Loading properties from database...")

    with db.get_connection() as conn:
        if parcel_id:
            query = "SELECT * FROM properties WHERE parcel_id = ?"
            df = pd.read_sql(query, conn, params=(parcel_id,))
        else:
            df = pd.read_sql("SELECT * FROM properties", conn)

    if len(df) == 0:
        logger.error("No properties found in database!")
        return 1

    logger.info(f"Calculating scores for {len(df)} properties...")

    # Calculate scores (need to pass db connection for Phase 2 document signals)
    scores = []
    with db.get_connection() as conn:
        for idx, row in df.iterrows():
            property_data = row.to_dict()
            score_data = calculate_property_score(property_data, db_conn=conn)
            scores.append(score_data)

            # Log progress every 1000 properties
            if (idx + 1) % 1000 == 0:
                logger.info(f"  Processed {idx + 1}/{len(df)} properties...")

    # Convert to DataFrame
    scores_df = pd.DataFrame(scores)

    # Log statistics
    tier_counts = scores_df['tier'].value_counts()
    logger.info("Score calculation complete:")
    logger.info(f"  Total scored: {len(scores_df)}")
    for tier in ['HOT', 'WARM', 'MONITOR', 'LOW']:
        count = tier_counts.get(tier, 0)
        pct = count / len(scores_df) * 100 if len(scores_df) > 0 else 0
        logger.info(f"  {tier}: {count} ({pct:.1f}%)")

    # Show score distribution
    if len(scores_df) > 0:
        logger.info(f"  Score range: {scores_df['distress_score'].min():.1f} - {scores_df['distress_score'].max():.1f}")
        logger.info(f"  Average score: {scores_df['distress_score'].mean():.1f}")

    # Save to database
    logger.info("Saving scores to database...")

    with db.get_connection() as conn:
        # Replace existing scores
        scores_df.to_sql('property_scores', conn, if_exists='replace', index=False)

    logger.info("Scores saved successfully!")

    return 0


def main():
    parser = argparse.ArgumentParser(
        description='Calculate distress scores for properties'
    )
    parser.add_argument(
        '--parcel-id',
        type=str,
        help='Calculate score for specific parcel only'
    )

    args = parser.parse_args()

    try:
        return calculate_all_scores(parcel_id=args.parcel_id)
    except Exception as e:
        logger.error(f"FAILED: {e}", exc_info=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
