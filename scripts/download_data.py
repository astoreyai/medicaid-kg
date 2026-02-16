"""Download public data files required by the Medicaid Knowledge Graph.

Downloads:
  1. Medicaid Provider Spending parquet (~2.94 GB) from CMS Azure blob
  2. NPPES National Provider Registry (~11 GB zip → CSV) from CMS
  3. US States GeoJSON (~800 KB) for map choropleth

Does NOT download (must be provided manually):
  - settings.yaml (custom HCPCS code classifications)
  - P3_typology_assignments.csv (custom state typology model)

Usage:
    python -m scripts.download_data               # Download all
    python -m scripts.download_data --parquet      # Parquet only
    python -m scripts.download_data --nppes        # NPPES only
    python -m scripts.download_data --geojson      # GeoJSON only
    python -m scripts.download_data --data-dir ./data  # Custom output directory
"""

import re
import zipfile
from pathlib import Path

import requests
from tqdm import tqdm

# ---------------------------------------------------------------------------
# Download URLs
# ---------------------------------------------------------------------------

PARQUET_URL = (
    "https://stopendataprod.blob.core.windows.net/datasets/"
    "medicaid-provider-spending/2026-02-09/"
    "medicaid-provider-spending.parquet"
)

NPPES_DOWNLOAD_PAGE = "https://download.cms.gov/nppes/NPI_Files.html"

GEOJSON_URL = (
    "https://raw.githubusercontent.com/PublicaMundi/"
    "MappingAPI/master/data/geojson/us-states.json"
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def stream_download(url: str, dest: Path, chunk_size: int = 1024 * 64) -> None:
    """Stream-download a file with a progress bar. Skips if file exists."""
    if dest.exists():
        size_mb = dest.stat().st_size / 1e6
        print(f"  Already exists: {dest} ({size_mb:.1f} MB) -- skipping")
        return

    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"  URL:  {url}")
    print(f"  Dest: {dest}")

    resp = requests.get(url, stream=True, timeout=60)
    resp.raise_for_status()
    total = int(resp.headers.get("content-length", 0))

    with open(dest, "wb") as f, tqdm(
        total=total, unit="B", unit_scale=True, desc=dest.name
    ) as pbar:
        for chunk in resp.iter_content(chunk_size=chunk_size):
            f.write(chunk)
            pbar.update(len(chunk))

    final_size = dest.stat().st_size
    print(f"  Done: {final_size / 1e9:.2f} GB")


def find_nppes_zip_url() -> str:
    """Scrape the CMS NPPES download page for the latest full-file ZIP URL."""
    print("  Checking CMS NPPES download page for latest file...")
    resp = requests.get(NPPES_DOWNLOAD_PAGE, timeout=30)
    resp.raise_for_status()

    # Look for the Full Replacement Monthly NPI File link (ZIP)
    # Pattern: NPPES_Data_Dissemination_<Month>_<Year>.zip
    matches = re.findall(
        r'href="([^"]*NPPES_Data_Dissemination_[^"]*\.zip)"', resp.text
    )
    if not matches:
        raise RuntimeError(
            f"Could not find NPPES ZIP download link on {NPPES_DOWNLOAD_PAGE}\n"
            "Please download manually from that page."
        )

    # Take the first match (should be the most recent full file)
    url = matches[0]
    if not url.startswith("http"):
        url = "https://download.cms.gov/nppes/" + url.lstrip("/")

    print(f"  Found: {url}")
    return url


def download_and_extract_nppes(data_dir: Path) -> None:
    """Download NPPES ZIP and extract the main CSV file."""
    nppes_csv = data_dir / "nppes.csv"
    if nppes_csv.exists():
        size_gb = nppes_csv.stat().st_size / 1e9
        print(f"  Already exists: {nppes_csv} ({size_gb:.1f} GB) -- skipping")
        return

    try:
        zip_url = find_nppes_zip_url()
    except RuntimeError as e:
        print(f"  WARNING: {e}")
        print("  Falling back to manual download instructions.")
        print_nppes_instructions(data_dir)
        return

    # Download the ZIP to a temporary location
    zip_dest = data_dir / "nppes_download.zip"
    stream_download(zip_url, zip_dest)

    # Extract the main NPI data file
    print("  Extracting NPPES CSV from ZIP (this may take a few minutes)...")
    with zipfile.ZipFile(zip_dest, "r") as zf:
        # Find the main data file (npidata_pfile_*.csv, NOT the header file)
        npi_files = [
            n for n in zf.namelist()
            if n.startswith("npidata_pfile_") and n.endswith(".csv")
        ]
        if not npi_files:
            print("  ERROR: No npidata_pfile_*.csv found in ZIP. Contents:")
            for name in zf.namelist()[:20]:
                print(f"    {name}")
            return

        src_name = npi_files[0]
        print(f"  Extracting: {src_name} → {nppes_csv}")

        # Extract with progress (file can be 11+ GB)
        info = zf.getinfo(src_name)
        total = info.file_size

        with zf.open(src_name) as src, open(nppes_csv, "wb") as dst, tqdm(
            total=total, unit="B", unit_scale=True, desc="nppes.csv"
        ) as pbar:
            while True:
                chunk = src.read(1024 * 64)
                if not chunk:
                    break
                dst.write(chunk)
                pbar.update(len(chunk))

    # Clean up ZIP
    zip_dest.unlink()
    print(f"  Done: {nppes_csv} ({nppes_csv.stat().st_size / 1e9:.1f} GB)")


def print_nppes_instructions(data_dir: Path) -> None:
    """Print manual NPPES download instructions."""
    print(f"  1. Visit: {NPPES_DOWNLOAD_PAGE}")
    print("  2. Download 'Full Replacement Monthly NPI File' (ZIP, ~1 GB)")
    print(f"  3. Extract the npidata_pfile_*.csv to: {data_dir}/nppes.csv")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(
        description="Download public data files for the Medicaid Knowledge Graph."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Output directory for data files (default: ./data)",
    )
    parser.add_argument("--parquet", action="store_true", help="Download parquet only")
    parser.add_argument("--nppes", action="store_true", help="Download NPPES only")
    parser.add_argument("--geojson", action="store_true", help="Download GeoJSON only")

    args = parser.parse_args()
    data_dir: Path = args.data_dir.resolve()
    data_dir.mkdir(parents=True, exist_ok=True)

    # If no specific flag, download everything
    download_all = not (args.parquet or args.nppes or args.geojson)

    print(f"Data directory: {data_dir}\n")

    # 1. Medicaid Provider Spending Parquet
    if download_all or args.parquet:
        print("=" * 60)
        print("Medicaid Provider Spending (Parquet, ~2.94 GB)")
        print("=" * 60)
        stream_download(
            PARQUET_URL, data_dir / "medicaid_provider_spending.parquet"
        )
        print()

    # 2. NPPES National Provider Registry
    if download_all or args.nppes:
        print("=" * 60)
        print("NPPES National Provider Registry (~11 GB extracted)")
        print("=" * 60)
        download_and_extract_nppes(data_dir)
        print()

    # 3. US States GeoJSON
    if download_all or args.geojson:
        print("=" * 60)
        print("US States GeoJSON (~800 KB)")
        print("=" * 60)
        stream_download(GEOJSON_URL, data_dir / "us-states.geojson")
        print()

    # 4. Remind about manual files
    print("=" * 60)
    print("Manual files (not auto-downloaded)")
    print("=" * 60)
    settings = data_dir / "settings.yaml"
    typology = data_dir / "P3_typology_assignments.csv"
    if not settings.exists():
        print(f"  MISSING: {settings}")
        print("    → HCPCS code classifications (200+ codes). Copy from research pipeline.")
    else:
        print(f"  OK: {settings}")
    if not typology.exists():
        print(f"  MISSING: {typology}")
        print("    → State survivorship typology model (P3 assignments). Copy from research pipeline.")
    else:
        print(f"  OK: {typology}")

    print("\nDone. Configure data paths in .env or use the defaults (./data/).")


if __name__ == "__main__":
    main()
