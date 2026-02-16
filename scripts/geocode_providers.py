#!/usr/bin/env python3
"""Geocode providers using CBSA centroid lookup.

Maps NPPES city+state to CBSA (Core-Based Statistical Area) centroids
for approximate lat/lon. This is an MVP geocoding approach - ~300 metros
cover the majority of providers.

Usage:
    python -m scripts.geocode_providers
"""

import sys
import csv
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.graph.store import get_graph
from backend.graph.models import MedEntityType
from backend.config import PROVIDER_GEO_CSV

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s"
)
log = logging.getLogger(__name__)

# CBSA centroids for major metros (approximate lat/lon)
# Source: Census Bureau CBSA definitions
CBSA_CENTROIDS = {
    # Top 50 metros by population
    ("NEW YORK", "NY"): (40.7128, -74.0060),
    ("LOS ANGELES", "CA"): (34.0522, -118.2437),
    ("CHICAGO", "IL"): (41.8781, -87.6298),
    ("DALLAS", "TX"): (32.7767, -96.7970),
    ("HOUSTON", "TX"): (29.7604, -95.3698),
    ("WASHINGTON", "DC"): (38.9072, -77.0369),
    ("PHILADELPHIA", "PA"): (39.9526, -75.1652),
    ("MIAMI", "FL"): (25.7617, -80.1918),
    ("ATLANTA", "GA"): (33.7490, -84.3880),
    ("BOSTON", "MA"): (42.3601, -71.0589),
    ("PHOENIX", "AZ"): (33.4484, -112.0740),
    ("SAN FRANCISCO", "CA"): (37.7749, -122.4194),
    ("RIVERSIDE", "CA"): (33.9533, -117.3962),
    ("DETROIT", "MI"): (42.3314, -83.0458),
    ("SEATTLE", "WA"): (47.6062, -122.3321),
    ("MINNEAPOLIS", "MN"): (44.9778, -93.2650),
    ("SAN DIEGO", "CA"): (32.7157, -117.1611),
    ("TAMPA", "FL"): (27.9506, -82.4572),
    ("DENVER", "CO"): (39.7392, -104.9903),
    ("ST LOUIS", "MO"): (38.6270, -90.1994),
    ("SAINT LOUIS", "MO"): (38.6270, -90.1994),
    ("BALTIMORE", "MD"): (39.2904, -76.6122),
    ("ORLANDO", "FL"): (28.5383, -81.3792),
    ("CHARLOTTE", "NC"): (35.2271, -80.8431),
    ("SAN ANTONIO", "TX"): (29.4241, -98.4936),
    ("PORTLAND", "OR"): (45.5152, -122.6784),
    ("SACRAMENTO", "CA"): (38.5816, -121.4944),
    ("PITTSBURGH", "PA"): (40.4406, -79.9959),
    ("AUSTIN", "TX"): (30.2672, -97.7431),
    ("LAS VEGAS", "NV"): (36.1699, -115.1398),
    ("CINCINNATI", "OH"): (39.1031, -84.5120),
    ("KANSAS CITY", "MO"): (39.0997, -94.5786),
    ("COLUMBUS", "OH"): (39.9612, -82.9988),
    ("INDIANAPOLIS", "IN"): (39.7684, -86.1581),
    ("CLEVELAND", "OH"): (41.4993, -81.6944),
    ("NASHVILLE", "TN"): (36.1627, -86.7816),
    ("SAN JOSE", "CA"): (37.3382, -121.8863),
    ("VIRGINIA BEACH", "VA"): (36.8529, -75.9780),
    ("JACKSONVILLE", "FL"): (30.3322, -81.6557),
    ("OKLAHOMA CITY", "OK"): (35.4676, -97.5164),
    ("RALEIGH", "NC"): (35.7796, -78.6382),
    ("MEMPHIS", "TN"): (35.1495, -90.0490),
    ("RICHMOND", "VA"): (37.5407, -77.4360),
    ("NEW ORLEANS", "LA"): (29.9511, -90.0715),
    ("LOUISVILLE", "KY"): (38.2527, -85.7585),
    ("SALT LAKE CITY", "UT"): (40.7608, -111.8910),
    ("BIRMINGHAM", "AL"): (33.5186, -86.8104),
    ("BUFFALO", "NY"): (42.8864, -78.8784),
    ("HARTFORD", "CT"): (41.7658, -72.6734),
    ("ROCHESTER", "NY"): (43.1566, -77.6088),
    # Additional cities
    ("MCALLEN", "TX"): (26.2034, -98.2300),
    ("HARLINGEN", "TX"): (26.1906, -97.6961),
    ("BROWNSVILLE", "TX"): (25.9017, -97.4975),
    ("EL PASO", "TX"): (31.7619, -106.4850),
    ("LAREDO", "TX"): (27.5036, -99.5076),
    ("CORPUS CHRISTI", "TX"): (27.8006, -97.3964),
    ("LUBBOCK", "TX"): (33.5779, -101.8552),
    ("ALBUQUERQUE", "NM"): (35.0844, -106.6504),
    ("TUCSON", "AZ"): (32.2226, -110.9747),
    ("JACKSON", "MS"): (32.2988, -90.1848),
    ("LITTLE ROCK", "AR"): (34.7465, -92.2896),
    ("COLUMBIA", "SC"): (34.0007, -81.0348),
    ("BATON ROUGE", "LA"): (30.4515, -91.1871),
    ("HONOLULU", "HI"): (21.3069, -157.8583),
    ("ANCHORAGE", "AK"): (61.2181, -149.9003),
}

# State capital fallbacks
STATE_CAPITALS = {
    "AL": (32.3792, -86.3077),
    "AK": (58.3005, -134.4197),
    "AZ": (33.4484, -112.0740),
    "AR": (34.7465, -92.2896),
    "CA": (38.5816, -121.4944),
    "CO": (39.7392, -104.9903),
    "CT": (41.7658, -72.6734),
    "DE": (39.1582, -75.5244),
    "DC": (38.9072, -77.0369),
    "FL": (30.4383, -84.2807),
    "GA": (33.7490, -84.3880),
    "HI": (21.3069, -157.8583),
    "ID": (43.6150, -116.2023),
    "IL": (39.7817, -89.6501),
    "IN": (39.7684, -86.1581),
    "IA": (41.5868, -93.6250),
    "KS": (39.0473, -95.6752),
    "KY": (38.1867, -84.8753),
    "LA": (30.4515, -91.1871),
    "ME": (44.3106, -69.7795),
    "MD": (38.9784, -76.4922),
    "MA": (42.3601, -71.0589),
    "MI": (42.7335, -84.5555),
    "MN": (44.9553, -93.1022),
    "MS": (32.2988, -90.1848),
    "MO": (38.5767, -92.1735),
    "MT": (46.5958, -112.0270),
    "NE": (40.8136, -96.7026),
    "NV": (39.1638, -119.7674),
    "NH": (43.2067, -71.5381),
    "NJ": (40.2206, -74.7699),
    "NM": (35.6672, -105.9644),
    "NY": (42.6526, -73.7562),
    "NC": (35.7796, -78.6382),
    "ND": (46.8083, -100.7837),
    "OH": (39.9612, -82.9988),
    "OK": (35.4676, -97.5164),
    "OR": (44.9429, -123.0351),
    "PA": (40.2732, -76.8867),
    "RI": (41.8240, -71.4128),
    "SC": (34.0007, -81.0348),
    "SD": (44.3668, -100.3538),
    "TN": (36.1627, -86.7816),
    "TX": (30.2672, -97.7431),
    "UT": (40.7608, -111.8910),
    "VT": (44.2601, -72.5754),
    "VA": (37.5407, -77.4360),
    "WA": (47.0379, -122.9007),
    "WV": (38.3498, -81.6326),
    "WI": (43.0731, -89.4012),
    "WY": (41.1400, -104.8202),
}


def geocode_provider(city: str | None, state: str | None) -> tuple[float, float] | None:
    """Look up approximate lat/lon for a provider."""
    if not state:
        return None

    # Try city+state match
    if city:
        city_upper = city.upper().strip()
        key = (city_upper, state)
        if key in CBSA_CENTROIDS:
            return CBSA_CENTROIDS[key]

    # Fall back to state capital
    return STATE_CAPITALS.get(state)


def main():
    log.info("Loading graph...")
    G = get_graph()

    PROVIDER_GEO_CSV.parent.mkdir(parents=True, exist_ok=True)

    matched = 0
    total = 0

    with open(PROVIDER_GEO_CSV, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["npi", "state", "city", "provider_type", "total_paid", "lat", "lon"]
        )

        for node_id, data in G.nodes(data=True):
            if data.get("entity_type") != MedEntityType.PROVIDER.value:
                continue

            total += 1
            city = data.get("city")
            state = data.get("state")

            coords = geocode_provider(city, state)
            if coords:
                matched += 1
                writer.writerow(
                    [
                        data.get("npi", ""),
                        state,
                        city or "",
                        data.get("provider_type", "Other"),
                        data.get("total_paid", 0),
                        coords[0],
                        coords[1],
                    ]
                )

    log.info(f"Geocoded {matched:,}/{total:,} providers ({matched / total * 100:.1f}%)")
    log.info(f"Output: {PROVIDER_GEO_CSV}")


if __name__ == "__main__":
    main()
