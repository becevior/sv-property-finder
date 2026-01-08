"""
Generate interactive HTML map of distressed properties using Folium.

This script:
1. Loads scored properties from database
2. Creates Folium map centered on Blaine County
3. Adds color-coded markers for each property
4. Includes property details in popups
5. Saves interactive HTML map

Usage:
    python scripts/generate_map.py
    python scripts/generate_map.py --tier HOT --output hot_properties.html
    python scripts/generate_map.py --min-score 25
"""
import argparse
import logging
import sys
from pathlib import Path
import json

import folium
from folium.plugins import MarkerCluster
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


def create_popup_html(property_data: dict, db) -> str:
    """
    Create HTML popup content for a property marker.

    Args:
        property_data: Dictionary with property fields
        db: DatabaseManager for querying documents

    Returns:
        HTML string for popup
    """
    # Parse signals from JSON
    try:
        signals = json.loads(property_data['signals'])
        signals_text = '<br>'.join(f"• {s.replace('_', ' ').title()}" for s in signals)
    except:
        signals_text = "None"

    # Format assessed value
    value = property_data.get('assessed_value')
    value_text = f"${value:,.0f}" if value else "N/A"

    # Owner location label
    owner_loc = property_data.get('owner_location', 'unknown')
    owner_loc_label = owner_loc.replace('-', ' ').title()

    # Create parcel viewer link
    parcel_url = config.PARCEL_VIEWER_URL.format(parcel_id=property_data['parcel_id'])

    # Get recorded documents and owner name for search
    docs_html = ""
    owner_name = property_data.get('owner_name', '')

    with db.get_connection() as conn:
        cursor = conn.execute("""
            SELECT document_number, document_type, recording_date
            FROM recorded_documents
            WHERE matched_parcel_id = ?
            ORDER BY recording_date DESC
            LIMIT 5
        """, (property_data['parcel_id'],))

        documents = cursor.fetchall()

        if documents:
            # Create Tyler portal search link - searches by owner name
            tyler_search_url = f"https://blainecountyid-web.tylerhost.net/web/"

            docs_html = f"""
            <tr>
                <td colspan="2" style="padding: 8px 2px 2px 2px;">
                    <b>Recorded Documents:</b><br>
                    <span style="background: #f0f0f0; padding: 2px 4px; font-family: Arial; font-size: 10px; border-radius: 3px; cursor: pointer; display: inline-block; margin-top: 3px;" onclick="navigator.clipboard.writeText('{owner_name}'); this.style.background='#d4edda';" title="Click to copy owner name">{owner_name}</span>
                    <a href="{tyler_search_url}" target="_blank" style="color: #0066cc; font-size: 9px; margin-left: 5px;" title="Open Tyler portal and search in Grantee/Grantor Name field">[Search]</a>
                </td>
            </tr>
            """
            for doc in documents:
                doc_number = doc[0]
                doc_type = doc[1]
                doc_date = doc[2][:10] if doc[2] else 'N/A'

                docs_html += f"""
            <tr>
                <td colspan="2" style="padding: 2px; font-size: 10px;">
                    • {doc_type[:30]}{"..." if len(doc_type) > 30 else ""} ({doc_date})
                </td>
            </tr>
                """

    # Create Google Maps search URL
    address = property_data.get('property_address', 'N/A')
    city = property_data.get('city', '')
    state = property_data.get('property_state', 'ID')
    zip_code = property_data.get('zip_code', '')

    full_address = f"{address}, {city}, {state} {zip_code}".replace('N/A', '').strip()
    google_maps_url = f"https://www.google.com/maps/search/?api=1&query={full_address.replace(' ', '+')}"

    html = f"""
    <div style="width: 320px; font-family: Arial, sans-serif;">
        <h4 style="margin: 0 0 10px 0;">
            <a href="{google_maps_url}" target="_blank" style="color: #0066cc; text-decoration: none;">
                {address}
            </a>
        </h4>
        <table style="width: 100%; font-size: 12px;">
            <tr>
                <td style="padding: 2px;"><b>City:</b></td>
                <td style="padding: 2px;">{property_data.get('city', 'N/A')}</td>
            </tr>
            <tr>
                <td style="padding: 2px;"><b>ZIP:</b></td>
                <td style="padding: 2px;">{property_data.get('zip_code', 'N/A')}</td>
            </tr>
            <tr>
                <td style="padding: 2px;"><b>Owner:</b></td>
                <td style="padding: 2px;">{property_data.get('owner_name', 'N/A')}</td>
            </tr>
            <tr>
                <td style="padding: 2px;"><b>Owner Location:</b></td>
                <td style="padding: 2px;">{owner_loc_label}</td>
            </tr>
            <tr>
                <td style="padding: 2px;"><b>Assessed Value:</b></td>
                <td style="padding: 2px;">{value_text}</td>
            </tr>
            <tr>
                <td colspan="2" style="padding: 8px 2px 2px 2px;"><b>Distress Score:</b></td>
            </tr>
            <tr>
                <td style="padding: 2px;"><b>Score:</b></td>
                <td style="padding: 2px;">{property_data.get('distress_score', 0):.1f}</td>
            </tr>
            <tr>
                <td style="padding: 2px;"><b>Tier:</b></td>
                <td style="padding: 2px;"><span style="font-weight: bold; color: {config.TIER_COLORS.get(property_data.get('tier'), 'gray')};">{property_data.get('tier', 'N/A')}</span></td>
            </tr>
            <tr>
                <td colspan="2" style="padding: 8px 2px 2px 2px;"><b>Signals:</b></td>
            </tr>
            <tr>
                <td colspan="2" style="padding: 2px; font-size: 11px;">{signals_text}</td>
            </tr>
            {docs_html}
        </table>
        <div style="margin-top: 10px; text-align: center;">
            <a href="{parcel_url}" target="_blank" style="color: #0066cc; text-decoration: none;">
                View on County Parcel Viewer →
            </a>
        </div>
    </div>
    """

    return html


def create_table_html(df: pd.DataFrame, db) -> str:
    """
    Create HTML table with sortable columns and document links.

    Args:
        df: DataFrame with property data
        db: DatabaseManager for querying documents

    Returns:
        HTML string for table view
    """
    # Prepare data rows
    rows_html = []

    with db.get_connection() as conn:
        for idx, row in df.iterrows():
            parcel_id = row.get('parcel_id')

            # Parse signals
            try:
                signals = json.loads(row['signals'])
                signals_display = ', '.join(s.replace('_', ' ').title() for s in signals)
            except:
                signals_display = "None"

            # Get recorded documents for this property
            cursor = conn.execute("""
                SELECT document_number, document_type, recording_date
                FROM recorded_documents
                WHERE matched_parcel_id = ?
                ORDER BY recording_date DESC
            """, (parcel_id,))

            documents = cursor.fetchall()

            # Build documents HTML with links
            if documents:
                # Get owner name for search
                owner_name = row.get('owner_name', '')
                tyler_portal_url = "https://blainecountyid-web.tylerhost.net/web/"

                docs_html = f'<div style="font-size: 11px;"><span style="background: #f0f0f0; padding: 1px 3px; font-size: 10px; border-radius: 2px; cursor: pointer;" onclick="navigator.clipboard.writeText(\'{owner_name}\'); this.style.background=\'#d4edda\';" title="Click to copy owner name">{owner_name}</span> <a href="{tyler_portal_url}" target="_blank" style="font-size: 9px;" title="Open Tyler portal to search">[Search]</a><br>'
                for doc in documents[:3]:  # Show max 3 documents
                    doc_number = doc[0]
                    doc_type = doc[1]
                    doc_date = doc[2]

                    docs_html += f'<div>• {doc_type[:30]}{"..." if len(doc_type) > 30 else ""} ({doc_date[:10]})</div>'

                if len(documents) > 3:
                    docs_html += f'<div style="font-style: italic; color: #666;">+ {len(documents) - 3} more</div>'
                docs_html += '</div>'
            else:
                docs_html = '<span style="color: #999;">None</span>'

            # Format value
            value = row.get('assessed_value')
            value_text = f"${value:,.0f}" if value else "N/A"

            # Tier color
            tier = row.get('tier', 'LOW')
            tier_color = config.TIER_COLORS.get(tier, 'gray')

            # Parcel viewer link
            parcel_url = config.PARCEL_VIEWER_URL.format(parcel_id=row['parcel_id'])

            row_html = f"""
            <tr>
                <td data-value="{row.get('distress_score', 0)}">{row.get('distress_score', 0):.1f}</td>
                <td><span style="color: {tier_color}; font-weight: bold;">{tier}</span></td>
                <td>{row.get('property_address', 'N/A')}</td>
                <td>{row.get('city', 'N/A')}</td>
                <td>{row.get('zip_code', 'N/A')}</td>
                <td>{row.get('owner_name', 'N/A')}</td>
                <td>{row.get('owner_location', 'unknown').replace('-', ' ').title()}</td>
                <td data-value="{value or 0}">{value_text}</td>
                <td>{signals_display}</td>
                <td>{docs_html}</td>
                <td><a href="{parcel_url}" target="_blank">Parcel</a></td>
            </tr>
            """
            rows_html.append(row_html)

    table_html = f"""
    <div id="table-view" class="view-content" style="display: none;">
        <div style="padding: 20px;">
            <h2>Properties Ranked by Distress Score</h2>
            <p>Total: {len(df)} properties | Click column headers to sort</p>

            <table id="properties-table">
                <thead>
                    <tr>
                        <th onclick="sortTable(0)" style="cursor: pointer;">Score ▼</th>
                        <th onclick="sortTable(1)" style="cursor: pointer;">Tier</th>
                        <th onclick="sortTable(2)" style="cursor: pointer;">Address</th>
                        <th onclick="sortTable(3)" style="cursor: pointer;">City</th>
                        <th onclick="sortTable(4)" style="cursor: pointer;">ZIP</th>
                        <th onclick="sortTable(5)" style="cursor: pointer;">Owner</th>
                        <th onclick="sortTable(6)" style="cursor: pointer;">Owner Location</th>
                        <th onclick="sortTable(7)" style="cursor: pointer;">Assessed Value</th>
                        <th onclick="sortTable(8)" style="cursor: pointer;">Signals</th>
                        <th>Documents</th>
                        <th>Parcel</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(rows_html)}
                </tbody>
            </table>
        </div>
    </div>
    """

    return table_html


def generate_map(tier: str = None, min_score: float = 0, output_file: Path = None):
    """
    Generate interactive map and table of distressed properties.

    Args:
        tier: Filter to specific tier ('HOT', 'WARM', 'MONITOR', 'LOW')
        min_score: Minimum distress score to include
        output_file: Path to save HTML file
    """
    # Initialize database
    db = init_database(config.DB_PATH)

    # Load scored properties with coordinates
    logger.info("Loading properties from database...")

    query = """
        SELECT p.*, s.distress_score, s.tier, s.signals, s.signal_count
        FROM properties p
        JOIN property_scores s ON p.parcel_id = s.parcel_id
        WHERE p.latitude IS NOT NULL
          AND p.longitude IS NOT NULL
    """
    params = []

    if tier:
        query += " AND s.tier = ?"
        params.append(tier)

    if min_score > 0:
        query += " AND s.distress_score >= ?"
        params.append(min_score)

    query += " ORDER BY s.distress_score DESC"

    with db.get_connection() as conn:
        df = pd.read_sql(query, conn, params=params)

    if len(df) == 0:
        logger.warning("No properties found matching criteria!")
        return 1

    logger.info(f"Generating map and table for {len(df)} properties...")

    # Create base map
    m = folium.Map(
        location=config.MAP_CENTER,
        zoom_start=config.MAP_ZOOM,
        tiles=config.MAP_TILES
    )

    # Create separate feature groups with marker clusters for each tier
    tier_groups = {}
    tier_clusters = {}
    for tier in ['HOT', 'WARM', 'MONITOR', 'LOW']:
        # Create a FeatureGroup for layer control
        fg = folium.FeatureGroup(name=tier, show=True)
        fg.add_to(m)

        # Get tier color
        tier_color = config.TIER_COLORS.get(tier, 'gray')

        # Create MarkerCluster with custom icon colors matching tier
        # Use icon_create_function to set cluster bubble color
        icon_create_function = f"""
        function(cluster) {{
            var childCount = cluster.getChildCount();
            var c = ' marker-cluster-';

            // Custom color for tier: {tier}
            return new L.DivIcon({{
                html: '<div style="background-color: {tier_color};"><span>' + childCount + '</span></div>',
                className: 'marker-cluster marker-cluster-{tier.lower()}',
                iconSize: new L.Point(40, 40)
            }});
        }}
        """

        mc = MarkerCluster(icon_create_function=icon_create_function)
        mc.add_to(fg)

        tier_groups[tier] = fg
        tier_clusters[tier] = mc

    # Add markers for each property to appropriate tier cluster
    for idx, row in df.iterrows():
        property_data = row.to_dict()
        tier = property_data['tier']
        color = config.TIER_COLORS.get(tier, 'gray')

        # Create popup with document links
        popup_html = create_popup_html(property_data, db)
        popup = folium.Popup(popup_html, max_width=350)

        # Marker size based on tier
        radius = 8 if tier == 'HOT' else 6 if tier == 'WARM' else 5

        # Add marker to appropriate tier cluster
        folium.CircleMarker(
            location=[property_data['latitude'], property_data['longitude']],
            radius=radius,
            color=color,
            fill=True,
            fillColor=color,
            fillOpacity=0.7,
            weight=2,
            popup=popup,
            tooltip=f"{property_data['property_address']} ({tier})"
        ).add_to(tier_clusters[tier])

    # Determine output path
    if output_file is None:
        output_file = config.EXPORTS_DIR / 'distress_map.html'

    # Save map to temporary file
    temp_map_file = config.EXPORTS_DIR / 'temp_map.html'
    m.save(str(temp_map_file))

    # Read the map HTML
    with open(temp_map_file, 'r') as f:
        map_html = f.read()

    # Extract feature group variable names from the generated HTML
    # Find the FeatureGroup variable names in order (HOT, WARM, MONITOR, LOW)
    import re
    fg_pattern = r'var (feature_group_[a-f0-9]+) = L\.featureGroup'
    fg_vars = re.findall(fg_pattern, map_html)

    # Map them to tier names (in the order we created them)
    tier_names = ['HOT', 'WARM', 'MONITOR', 'LOW']
    tier_var_mapping = {}
    for i, tier in enumerate(tier_names):
        if i < len(fg_vars):
            tier_var_mapping[tier] = fg_vars[i]

    logger.info(f"Tier variable mapping: {tier_var_mapping}")

    # Create table HTML with document links
    table_html = create_table_html(df, db)

    # Calculate tier counts for summary
    tier_counts = df['tier'].value_counts()
    summary_text = f"Total: {len(df)} | "
    summary_text += " | ".join([f"{tier}: {tier_counts.get(tier, 0)}" for tier in ['HOT', 'WARM', 'MONITOR', 'LOW']])

    # Create wrapper HTML with tabs
    wrapper_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Blaine County Distressed Properties</title>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
            * {{
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }}

            body {{
                font-family: Arial, sans-serif;
            }}

            .tabs {{
                display: flex;
                background-color: #333;
                position: fixed;
                top: 0;
                left: 0;
                right: 0;
                z-index: 10000;
                pointer-events: auto;
            }}

            .tab {{
                padding: 15px 30px;
                color: white;
                cursor: pointer;
                border: none;
                background: none;
                font-size: 16px;
                transition: background-color 0.3s;
                pointer-events: auto;
            }}

            .tab:hover {{
                background-color: #555;
            }}

            .tab.active {{
                background-color: #0066cc;
            }}

            .summary-bar {{
                background-color: #f5f5f5;
                padding: 10px 20px;
                border-bottom: 1px solid #ddd;
                font-size: 14px;
                color: #333;
                position: fixed;
                top: 60px;
                left: 0;
                right: 0;
                z-index: 9999;
            }}

            .view-content {{
                margin-top: 95px;
                height: calc(100vh - 95px);
                overflow: auto;
                position: relative;
                z-index: 1;
            }}

            #map-view {{
                display: block;
            }}

            #map-view iframe,
            #map-view > div {{
                height: 100% !important;
            }}

            /* Table styles */
            table {{
                width: 100%;
                border-collapse: collapse;
                margin-top: 20px;
            }}

            th, td {{
                padding: 12px;
                text-align: left;
                border-bottom: 1px solid #ddd;
            }}

            th {{
                background-color: #0066cc;
                color: white;
                position: sticky;
                top: 0;
                user-select: none;
            }}

            tr:hover {{
                background-color: #f5f5f5;
            }}

            tr:nth-child(even) {{
                background-color: #f9f9f9;
            }}

            a {{
                color: #0066cc;
                text-decoration: none;
            }}

            a:hover {{
                text-decoration: underline;
            }}

            /* Custom marker cluster styles for tier colors */
            .marker-cluster div {{
                border-radius: 50%;
                text-align: center;
                font-family: Arial, sans-serif;
                font-weight: bold;
                width: 40px;
                height: 40px;
                line-height: 40px;
                color: white;
                border: 2px solid rgba(255, 255, 255, 0.9);
                box-shadow: 0 0 8px rgba(0, 0, 0, 0.3);
            }}

            .marker-cluster span {{
                line-height: 40px;
            }}
        </style>
    </head>
    <body>
        <div class="tabs">
            <button class="tab active" onclick="showView('map')">Map View</button>
            <button class="tab" onclick="showView('table')">Table View</button>
        </div>

        <div class="summary-bar">
            <strong>Blaine County Distressed Properties:</strong> {summary_text}
        </div>

        <!-- Legend for map view only -->
        <div id="map-legend" style="position: fixed;
                    top: 105px; right: 10px;
                    width: 180px;
                    background-color: rgba(255, 255, 255, 0.95);
                    border: 2px solid #333;
                    z-index: 9998;
                    font-size: 12px;
                    padding: 10px;
                    border-radius: 5px;
                    box-shadow: 0 2px 4px rgba(0,0,0,0.2);
                    font-family: Arial, sans-serif;
                    display: block;">
            <div style="font-weight: bold; margin-bottom: 8px; font-size: 13px; color: #333;">
                Filter by Tier
            </div>
            <div style="line-height: 2.0;">
                <div style="margin-bottom: 3px;">
                    <label style="cursor: pointer; display: flex; align-items: center;">
                        <input type="checkbox" id="tier-HOT" checked onchange="toggleTier('HOT')" style="margin-right: 8px;">
                        <span style="color: red; font-size: 14px;">●</span>
                        <span style="margin-left: 5px;">HOT (≥50)</span>
                    </label>
                </div>
                <div style="margin-bottom: 3px;">
                    <label style="cursor: pointer; display: flex; align-items: center;">
                        <input type="checkbox" id="tier-WARM" checked onchange="toggleTier('WARM')" style="margin-right: 8px;">
                        <span style="color: orange; font-size: 14px;">●</span>
                        <span style="margin-left: 5px;">WARM (25-49)</span>
                    </label>
                </div>
                <div style="margin-bottom: 3px;">
                    <label style="cursor: pointer; display: flex; align-items: center;">
                        <input type="checkbox" id="tier-MONITOR" checked onchange="toggleTier('MONITOR')" style="margin-right: 8px;">
                        <span style="color: #DAA520; font-size: 14px;">●</span>
                        <span style="margin-left: 5px;">MONITOR (10-24)</span>
                    </label>
                </div>
                <div>
                    <label style="cursor: pointer; display: flex; align-items: center;">
                        <input type="checkbox" id="tier-LOW" checked onchange="toggleTier('LOW')" style="margin-right: 8px;">
                        <span style="color: gray; font-size: 14px;">●</span>
                        <span style="margin-left: 5px;">LOW (&lt;10)</span>
                    </label>
                </div>
            </div>
        </div>

        <div id="map-view" class="view-content">
            {map_html}
        </div>

        {table_html}

        <script>
            // Tier variable mapping from Folium-generated names
            const tierVariables = {json.dumps(tier_var_mapping)};

            // Store map reference
            let leafletMap = null;
            let tierLayers = {{}};

            // Initialize map layers
            function initializeMapLayers() {{
                // Find the Leaflet map instance
                const mapDiv = document.querySelector('#map-view .folium-map');
                if (!mapDiv) {{
                    setTimeout(initializeMapLayers, 500);
                    return;
                }}

                // Get the Leaflet map from window objects
                for (let key in window) {{
                    try {{
                        if (window[key] && window[key]._container === mapDiv) {{
                            leafletMap = window[key];
                            break;
                        }}
                    }} catch(e) {{}}
                }}

                if (!leafletMap) {{
                    setTimeout(initializeMapLayers, 500);
                    return;
                }}

                // Map tier names to their actual FeatureGroup variables
                for (const tierName in tierVariables) {{
                    const varName = tierVariables[tierName];
                    if (window[varName]) {{
                        tierLayers[tierName] = window[varName];
                    }}
                }}

                console.log('Map initialized. Tier layers:', tierLayers);
            }}

            // Start initialization when DOM is ready
            if (document.readyState === 'loading') {{
                document.addEventListener('DOMContentLoaded', initializeMapLayers);
            }} else {{
                setTimeout(initializeMapLayers, 1000);
            }}

            // Toggle tier visibility
            function toggleTier(tierName) {{
                const checkbox = document.getElementById('tier-' + tierName);
                const layer = tierLayers[tierName];

                if (!leafletMap) {{
                    console.error('Map not initialized');
                    return;
                }}

                if (!layer) {{
                    console.error('Layer not found for tier:', tierName);
                    return;
                }}

                if (checkbox.checked) {{
                    if (!leafletMap.hasLayer(layer)) {{
                        leafletMap.addLayer(layer);
                    }}
                }} else {{
                    if (leafletMap.hasLayer(layer)) {{
                        leafletMap.removeLayer(layer);
                    }}
                }}

                console.log('Toggled tier:', tierName, 'checked:', checkbox.checked);
            }}

            function showView(viewName) {{
                // Hide all views
                document.getElementById('map-view').style.display = 'none';
                document.getElementById('table-view').style.display = 'none';

                // Hide/show legend based on view
                const legend = document.getElementById('map-legend');

                // Remove active class from all tabs
                const tabs = document.querySelectorAll('.tab');
                tabs.forEach(tab => tab.classList.remove('active'));

                // Show selected view
                if (viewName === 'map') {{
                    document.getElementById('map-view').style.display = 'block';
                    legend.style.display = 'block';
                    tabs[0].classList.add('active');
                }} else if (viewName === 'table') {{
                    document.getElementById('table-view').style.display = 'block';
                    legend.style.display = 'none';
                    tabs[1].classList.add('active');
                }}
            }}

            function sortTable(columnIndex) {{
                const table = document.getElementById('properties-table');
                const tbody = table.querySelector('tbody');
                const rows = Array.from(tbody.querySelectorAll('tr'));

                // Determine sort direction
                const currentDirection = table.getAttribute('data-sort-dir-' + columnIndex) || 'asc';
                const newDirection = currentDirection === 'asc' ? 'desc' : 'asc';
                table.setAttribute('data-sort-dir-' + columnIndex, newDirection);

                // Sort rows
                rows.sort((a, b) => {{
                    const cellA = a.cells[columnIndex];
                    const cellB = b.cells[columnIndex];

                    // Use data-value attribute if available (for numbers)
                    let valueA = cellA.getAttribute('data-value') || cellA.textContent.trim();
                    let valueB = cellB.getAttribute('data-value') || cellB.textContent.trim();

                    // Try to parse as numbers
                    const numA = parseFloat(valueA.replace(/[$,]/g, ''));
                    const numB = parseFloat(valueB.replace(/[$,]/g, ''));

                    let comparison = 0;
                    if (!isNaN(numA) && !isNaN(numB)) {{
                        comparison = numA - numB;
                    }} else {{
                        comparison = valueA.localeCompare(valueB);
                    }}

                    return newDirection === 'asc' ? comparison : -comparison;
                }});

                // Reorder table
                rows.forEach(row => tbody.appendChild(row));

                // Update header indicators
                const headers = table.querySelectorAll('th');
                headers.forEach((header, idx) => {{
                    const text = header.textContent.replace(' ▲', '').replace(' ▼', '');
                    if (idx === columnIndex) {{
                        header.textContent = text + (newDirection === 'asc' ? ' ▲' : ' ▼');
                    }} else {{
                        header.textContent = text;
                    }}
                }});
            }}
        </script>
    </body>
    </html>
    """

    # Save final HTML
    logger.info(f"Saving map and table to: {output_file}")
    with open(output_file, 'w') as f:
        f.write(wrapper_html)

    # Clean up temp file
    temp_map_file.unlink()

    logger.info(f"SUCCESS: Map and table generated with {len(df)} properties!")
    logger.info(f"Open in browser: file://{output_file.absolute()}")

    return 0


def main():
    parser = argparse.ArgumentParser(
        description='Generate interactive map of distressed properties'
    )
    parser.add_argument(
        '--tier',
        type=str,
        choices=['HOT', 'WARM', 'MONITOR', 'LOW'],
        help='Filter to specific tier'
    )
    parser.add_argument(
        '--min-score',
        type=float,
        default=0,
        help='Minimum distress score to include'
    )
    parser.add_argument(
        '--output',
        type=Path,
        help='Output HTML file path (default: data/exports/distress_map.html)'
    )

    args = parser.parse_args()

    try:
        return generate_map(
            tier=args.tier,
            min_score=args.min_score,
            output_file=args.output
        )
    except Exception as e:
        logger.error(f"FAILED: {e}", exc_info=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
