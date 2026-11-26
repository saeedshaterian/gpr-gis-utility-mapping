from pathlib import Path

ROOT = Path(r"E:\Research\gpr-gis-utility-mapping")

folders = [
    "data/raw",
    "data/processed",
    "data/metadata",
    "src",
    "tests",
    "notebooks",
    "gis",
    "simulations",
    "outputs/figures",
    "outputs/tables",
    "outputs/reports",
    "docs",
]

for folder in folders:
    path = ROOT / folder
    path.mkdir(parents=True, exist_ok=True)
    print(f"READY: {path}")

files = {
    "README.md": (
        "# GPR-GIS Utility Mapping\n\n"
        "Independent engineering research project.\n\n"
        "## Objective\n"
        "Develop a reproducible workflow for GPR data "
        "processing, GIS integration, utility mapping "
        "and spatial data quality management.\n\n"
        "## Data Source\n"
        "University of Twente / 4TU.ResearchData\n\n"
        "DOI: 10.4121/96303227-5886-41c9-8607-70fdd2cfe7c1\n\n"
        "## Status\n"
        "Project initialization.\n"
    ),

    "requirements.txt": (
        "numpy\n"
        "pandas\n"
        "scipy\n"
        "matplotlib\n"
        "segyio\n"
        "geopandas\n"
        "shapely\n"
        "pyproj\n"
        "pyogrio\n"
        "scikit-learn\n"
        "h5py\n"
        "pytest\n"
        "jupyterlab\n"
    ),

    ".gitignore": (
        ".venv*/\n"
        "__pycache__/\n"
        ".ipynb_checkpoints/\n"
        ".pytest_cache/\n"
        "data/raw/\n"
        "data/processed/\n"
        "*.sgy\n"
        "*.segy\n"
        "*.h5\n"
        "*.zip\n"
    ),
}

for filename, content in files.items():
    path = ROOT / filename

    if not path.exists():
        path.write_text(content, encoding="utf-8")
        print(f"CREATED: {filename}")

print("\nPROJECT INITIALIZATION COMPLETED")
print(f"Project directory: {ROOT}")