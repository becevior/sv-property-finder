"""
ArcGIS REST API client for querying Blaine County parcel data.
"""
import requests
import logging
import time
import re
from typing import List, Dict, Any, Optional, Tuple

import config

logger = logging.getLogger(__name__)


class ArcGISClient:
    """Client for interacting with ArcGIS REST API services."""

    def __init__(self, service_url: str = config.ARCGIS_SERVICE_URL):
        self.service_url = service_url
        self.query_endpoint = f"{service_url}/query"

    def query_parcels(
        self,
        where_clause: str = "1=1",
        fields: str = "*",
        return_geometry: bool = True,
        offset: int = 0,
        limit: int = config.API_MAX_RECORDS_PER_REQUEST
    ) -> Dict[str, Any]:
        """
        Query parcels from ArcGIS REST API.

        Args:
            where_clause: SQL WHERE clause for filtering
            fields: Comma-separated list of fields or '*' for all
            return_geometry: Whether to include geometry in response
            offset: Record offset for pagination
            limit: Maximum records to return

        Returns:
            API response as dictionary

        Raises:
            requests.RequestException: If API request fails
        """
        params = {
            'where': where_clause,
            'outFields': fields,
            'returnGeometry': 'true' if return_geometry else 'false',
            'outSR': '4326',  # WGS84 coordinate system
            'f': 'json',
            'resultOffset': offset,
            'resultRecordCount': limit
        }

        for attempt in range(config.API_RETRY_ATTEMPTS):
            try:
                logger.debug(f"Querying API: offset={offset}, limit={limit}")
                response = requests.get(
                    self.query_endpoint,
                    params=params,
                    timeout=config.API_TIMEOUT
                )
                response.raise_for_status()
                data = response.json()

                # Check for API errors
                if 'error' in data:
                    raise Exception(f"API error: {data['error']}")

                return data

            except requests.RequestException as e:
                logger.warning(f"API request failed (attempt {attempt + 1}/{config.API_RETRY_ATTEMPTS}): {e}")
                if attempt < config.API_RETRY_ATTEMPTS - 1:
                    time.sleep(config.API_RETRY_DELAY)
                else:
                    raise

    def get_all_parcels_paginated(
        self,
        where_clause: str = "1=1",
        fields: str = "*",
        return_geometry: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Fetch all parcels matching criteria, handling pagination automatically.

        Args:
            where_clause: SQL WHERE clause for filtering
            fields: Comma-separated list of fields or '*' for all
            return_geometry: Whether to include geometry in response

        Returns:
            List of all features from API
        """
        all_features = []
        offset = 0
        batch_num = 1

        while True:
            logger.info(f"Fetching batch {batch_num} (offset {offset})...")

            response = self.query_parcels(
                where_clause=where_clause,
                fields=fields,
                return_geometry=return_geometry,
                offset=offset
            )

            features = response.get('features', [])
            if not features:
                logger.info(f"No more features found. Total: {len(all_features)}")
                break

            all_features.extend(features)
            logger.info(f"Batch {batch_num}: {len(features)} features (total: {len(all_features)})")

            # Check if we've received fewer records than requested (indicates last batch)
            if len(features) < config.API_MAX_RECORDS_PER_REQUEST:
                logger.info(f"Last batch received. Total features: {len(all_features)}")
                break

            offset += config.API_MAX_RECORDS_PER_REQUEST
            batch_num += 1

            # Small delay to be nice to the server
            time.sleep(0.5)

        return all_features

    def extract_coordinates(self, geometry: Optional[Dict[str, Any]]) -> Tuple[Optional[float], Optional[float]]:
        """
        Extract centroid coordinates from ESRI geometry.

        Args:
            geometry: ESRI geometry object (typically polygon with rings)

        Returns:
            Tuple of (longitude, latitude) or (None, None) if extraction fails
        """
        if not geometry:
            return None, None

        try:
            # For polygons, geometry contains 'rings' array
            if 'rings' in geometry and geometry['rings']:
                # Calculate centroid from first ring
                ring = geometry['rings'][0]
                if ring:
                    # Simple centroid calculation (average of all points)
                    lons = [point[0] for point in ring]
                    lats = [point[1] for point in ring]
                    lon = sum(lons) / len(lons)
                    lat = sum(lats) / len(lats)
                    return lon, lat

            # For points
            elif 'x' in geometry and 'y' in geometry:
                return geometry['x'], geometry['y']

        except Exception as e:
            logger.warning(f"Failed to extract coordinates from geometry: {e}")

        return None, None

    def parse_mailing_state(self, mail_adrs_fields: List[str]) -> Optional[str]:
        """
        Extract state code from mailing address fields.

        The API provides mail_adrs1 through mail_adrs5 which contain multi-line addresses.
        We need to parse these to extract the state code.

        Common formats:
        - "CITY, STATE ZIP"
        - "STATE ZIP"
        - Two-letter state code

        Args:
            mail_adrs_fields: List of address line strings

        Returns:
            Two-letter state code or None
        """
        if not mail_adrs_fields:
            return None

        # Combine all non-empty address fields
        address_text = ' '.join(filter(None, mail_adrs_fields))

        if not address_text:
            return None

        # Pattern to match state codes (2 uppercase letters)
        # Looking for patterns like ", CA ", " CA ", " CA 9", etc.
        state_pattern = r'\b([A-Z]{2})\b'

        matches = re.findall(state_pattern, address_text.upper())

        # Return the last match (state is typically at end of address)
        if matches:
            potential_state = matches[-1]
            # Verify it's a valid US state
            if potential_state in config.US_STATES:
                return potential_state

        return None


def create_client() -> ArcGISClient:
    """Create and return a new ArcGIS client instance."""
    return ArcGISClient()
