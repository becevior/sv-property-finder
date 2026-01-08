"""
Distress signal scoring engine.

Phase 1: Absentee owner signals
Phase 2: Recorded documents (liens, notices, foreclosures)
"""
import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
import sqlite3

import config

logger = logging.getLogger(__name__)


# Document type to signal mapping
DOCUMENT_TYPE_SIGNALS = {
    'LIS PENDENS': 'lis_pendens',
    'NOTICE OF DEFAULT': 'notice_of_default',
    'NOTICE OF DEFAULT, TRUSTEE SALE & THEIR AMENDMENTS': 'notice_of_default',
    'FORECLOSURE': 'foreclosure',
    'FEDERALTAX LIEN': 'federal_tax_lien',
    'STATE TAX LIENS, CONTINUATIONS&RENEWALS': 'state_tax_lien',
    'COUNTY LIEN': 'county_lien',
    'JUDGMENT': 'judgment',
    'ABSTRACT JUDGMENT': 'judgment',
    'DEFAULT JUDGMENT': 'judgment',
    'SUMMARY JUDGMENT': 'judgment',
    'FOREIGN JUDGMENT': 'judgment',
    'NOTICE OF CLAIM OF LIEN MECHANICS': 'mechanics_lien',

    # Negative signals (releases)
    'RELEASE & SATISFACTION OF LIS PENDENS': 'lis_pendens_release',
    'RECISSION OF NOTICE OF DEFAULT': 'notice_of_default_rescission',
    'RELEASE OF FEDERAL TAX LIEN': 'tax_lien_release',
    'RELEASE OF STATE TAX LIEN, PARTIAL & FULL': 'tax_lien_release',
    'RELEASE OF COUNTY LIEN': 'tax_lien_release',
    'SATISFACTION OF JUDGMENT': 'judgment_satisfaction',
    'RELEASE OF JUDGMENT': 'judgment_satisfaction',
    'PARTIAL RELEASE OF JUDGMENT': 'judgment_satisfaction',
}


def detect_entity_type(owner_name: str) -> Dict[str, bool]:
    """
    Detect entity type from owner name.

    Args:
        owner_name: Owner name string

    Returns:
        Dictionary with entity type flags
    """
    if not owner_name:
        return {'is_llc': False, 'is_trust': False, 'is_corp': False, 'is_entity': False}

    owner_upper = owner_name.upper()

    is_llc = 'LLC' in owner_upper
    is_trust = 'TRUST' in owner_upper or 'TRUSTEE' in owner_upper
    is_corp = 'CORP' in owner_upper or ' INC' in owner_upper
    is_entity = is_llc or is_trust or is_corp

    return {
        'is_llc': is_llc,
        'is_trust': is_trust,
        'is_corp': is_corp,
        'is_entity': is_entity
    }


def count_owner_properties(owner_name: str, db_conn: sqlite3.Connection) -> int:
    """
    Count how many properties this owner has in the database.

    Args:
        owner_name: Owner name to search for
        db_conn: Database connection

    Returns:
        Number of properties owned
    """
    cursor = db_conn.execute("""
        SELECT COUNT(*) FROM properties WHERE owner_name = ?
    """, (owner_name,))

    return cursor.fetchone()[0]


def detect_signals(property_data: Dict[str, Any], db_conn: Optional[sqlite3.Connection] = None) -> List[str]:
    """
    Detect distress signals for a property.

    Phase 1: Absentee signals
    Phase 2: Recorded documents
    Phase 3: Entity ownership signals

    Args:
        property_data: Dictionary with property fields
        db_conn: Optional database connection for querying recorded documents

    Returns:
        List of signal identifiers
    """
    signals = []

    # Phase 1: Absentee owner signals
    owner_location = property_data.get('owner_location')

    if owner_location == 'out-of-state':
        signals.append('absentee_out_of_state')
    elif owner_location == 'out-of-country':
        signals.append('absentee_out_of_country')

    # Phase 2: Recorded document signals
    has_liens = False
    if db_conn:
        parcel_id = property_data.get('parcel_id')
        if parcel_id:
            # Query recorded documents for this property
            cursor = db_conn.execute("""
                SELECT document_type
                FROM recorded_documents
                WHERE matched_parcel_id = ?
            """, (parcel_id,))

            documents = cursor.fetchall()

            for doc in documents:
                doc_type = doc[0]
                # Map document type to signal
                signal = DOCUMENT_TYPE_SIGNALS.get(doc_type)
                if signal:
                    signals.append(signal)
                    # Track if this property has any liens/distress docs
                    if not signal.endswith('_release') and not signal.endswith('_rescission') and not signal.endswith('_satisfaction'):
                        has_liens = True

    # Phase 3: Entity ownership signals
    owner_name = property_data.get('owner_name', '')
    entity_info = detect_entity_type(owner_name)

    if db_conn and entity_info['is_entity']:
        # Count properties owned by this entity
        property_count = count_owner_properties(owner_name, db_conn)

        # Determine entity-based signals
        if entity_info['is_trust'] and owner_location == 'in-state' and not has_liens:
            # In-state trust with no liens = stable estate planning
            signals.append('trust_in_state_no_liens')

        elif entity_info['is_llc'] and property_count == 1 and not has_liens:
            # Single-property LLC with no liens = simple asset protection
            signals.append('llc_single_property_no_liens')

        if has_liens:
            # Any entity with liens = business distress
            signals.append('entity_with_liens')

            if entity_info['is_llc'] and property_count > 1:
                # Multi-property LLC with liens = overleveraged investor
                signals.append('llc_multi_property_with_liens')

    return signals


def calculate_raw_score(signals: List[str]) -> float:
    """
    Calculate raw distress score from signals.

    Args:
        signals: List of detected signal identifiers

    Returns:
        Raw score (sum of signal weights)
    """
    return sum(config.SIGNAL_WEIGHTS.get(signal, 0) for signal in signals)


def classify_tier(score: float) -> str:
    """
    Classify property into distress tier based on score.

    Args:
        score: Distress score (0-100)

    Returns:
        Tier: 'HOT', 'WARM', 'MONITOR', or 'LOW'
    """
    if score >= config.TIER_THRESHOLDS['HOT']:
        return 'HOT'
    elif score >= config.TIER_THRESHOLDS['WARM']:
        return 'WARM'
    elif score >= config.TIER_THRESHOLDS['MONITOR']:
        return 'MONITOR'
    else:
        return 'LOW'


def calculate_property_score(property_data: Dict[str, Any], db_conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """
    Calculate complete distress score for a property.

    Args:
        property_data: Dictionary with property fields
        db_conn: Optional database connection for querying recorded documents

    Returns:
        Dictionary with score, tier, signals, etc.
    """
    # Detect signals (Phase 1 + Phase 2)
    signals = detect_signals(property_data, db_conn)

    # Calculate score
    raw_score = calculate_raw_score(signals)

    # Clamp to reasonable range (can be negative if many releases)
    normalized_score = max(0, min(100, raw_score))

    # Classify tier
    tier = classify_tier(normalized_score)

    return {
        'parcel_id': property_data['parcel_id'],
        'distress_score': normalized_score,
        'tier': tier,
        'signal_count': len(signals),
        'signals': json.dumps(signals),  # Store as JSON string
        'calculated_at': datetime.now().isoformat()
    }
