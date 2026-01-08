"""
Database connection and schema management for Blaine County property data.
"""
import sqlite3
from pathlib import Path
from typing import Optional, List, Dict, Any
from contextlib import contextmanager
import logging

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages SQLite database connections and schema."""

    def __init__(self, db_path: Path):
        self.db_path = db_path

    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable column access by name
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            conn.close()

    def create_schema(self):
        """Create all database tables and indexes."""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Properties table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS properties (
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
                    owner_location TEXT,
                    imported_at TEXT,
                    CONSTRAINT chk_absentee CHECK (is_absentee IN (0, 1)),
                    CONSTRAINT chk_owner_location CHECK (
                        owner_location IN ('in-state', 'out-of-state', 'out-of-country', 'unknown')
                    )
                )
            """)

            # Property scores table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS property_scores (
                    parcel_id TEXT PRIMARY KEY,
                    distress_score REAL,
                    tier TEXT,
                    signal_count INTEGER,
                    signals TEXT,
                    calculated_at TEXT,
                    FOREIGN KEY (parcel_id) REFERENCES properties(parcel_id),
                    CONSTRAINT chk_tier CHECK (tier IN ('HOT', 'WARM', 'MONITOR', 'LOW'))
                )
            """)

            # Recorded documents table (from Tyler portal)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS recorded_documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_number TEXT UNIQUE NOT NULL,
                    recording_date TEXT,
                    document_type TEXT,
                    grantor TEXT,
                    grantee TEXT,
                    notes TEXT,
                    matched_parcel_id TEXT,
                    imported_at TEXT,
                    FOREIGN KEY (matched_parcel_id) REFERENCES properties(parcel_id)
                )
            """)

            # Indexes for performance
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_props_zip ON properties(zip_code)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_props_absentee ON properties(is_absentee)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_scores_tier ON property_scores(tier)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_scores_score ON property_scores(distress_score DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_docs_grantee ON recorded_documents(grantee)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_docs_type ON recorded_documents(document_type)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_docs_parcel ON recorded_documents(matched_parcel_id)")

            logger.info("Database schema created successfully")

    def get_property_count(self) -> int:
        """Get total number of properties in database."""
        with self.get_connection() as conn:
            cursor = conn.execute("SELECT COUNT(*) FROM properties")
            return cursor.fetchone()[0]

    def get_properties_by_zip(self, zip_code: str) -> List[Dict[str, Any]]:
        """Get all properties in a specific ZIP code."""
        with self.get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM properties WHERE zip_code = ?",
                (zip_code,)
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_scored_properties(self, tier: Optional[str] = None, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get properties with scores, optionally filtered by tier.

        Args:
            tier: Filter by tier ('HOT', 'WARM', 'MONITOR', 'LOW')
            limit: Maximum number of results
        """
        query = """
            SELECT p.*, s.distress_score, s.tier, s.signal_count, s.signals, s.calculated_at
            FROM properties p
            JOIN property_scores s ON p.parcel_id = s.parcel_id
        """
        params = []

        if tier:
            query += " WHERE s.tier = ?"
            params.append(tier)

        query += " ORDER BY s.distress_score DESC"

        if limit:
            query += " LIMIT ?"
            params.append(limit)

        with self.get_connection() as conn:
            cursor = conn.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def clear_table(self, table_name: str):
        """Clear all data from a table."""
        with self.get_connection() as conn:
            conn.execute(f"DELETE FROM {table_name}")
            logger.info(f"Cleared table: {table_name}")


def init_database(db_path: Path) -> DatabaseManager:
    """Initialize database and create schema if needed."""
    db_manager = DatabaseManager(db_path)
    db_manager.create_schema()
    return db_manager
