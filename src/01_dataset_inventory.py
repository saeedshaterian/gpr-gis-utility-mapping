from pathlib import Path
import hashlib
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw"
METADATA = ROOT / "data" / "metadata"
TABLES = ROOT / "outputs" / "tables"
REPORTS = ROOT / "outputs" / "reports"

TABLES.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)


def calculate_md5(path):
    digest = hashlib.md5()

    with path.open("rb") as file:
        for chunk in iter(
            lambda: file.read(1024 * 1024), b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


# 1. Raw file inventory

records = []

for path in sorted(RAW.rglob("*")):
    if not path.is_file():
        continue

    records.append({
        "relative_path": path.relative_to(ROOT).as_posix(),
        "filename": path.name,
        "extension": path.suffix.lower(),
        "size_bytes": path.stat().st_size,
        "md5": calculate_md5(path),
    })

inventory = pd.DataFrame(
    records,
    columns=[
        "relative_path",
        "filename",
        "extension",
        "size_bytes",
        "md5",
    ],
)

inventory.to_csv(
    TABLES / "raw_file_inventory.csv",
    index=False,
)

print("\nRAW DATA INVENTORY")
print("=" * 70)

if inventory.empty:
    print("WARNING: No raw files found.")
else:
    print(inventory["extension"].value_counts())
    print(f"Total files: {len(inventory)}")


# 2. Read metadata without changing original values

metadata_files = sorted(
    METADATA.glob("Metadata*.csv")
)

if len(metadata_files) != 1:
    raise RuntimeError(
        "Expected exactly one Metadata CSV file. "
        f"Found: {metadata_files}"
    )

metadata_path = metadata_files[0]

df = pd.read_csv(
    metadata_path,
    sep=";",
    dtype=str,
    keep_default_na=False,
    encoding="utf-8-sig",
)

clean = df.apply(
    lambda column: column.str.strip()
)

print("\nMETADATA STRUCTURE")
print("=" * 70)
print(f"Rows: {len(df)}")
print(f"Columns: {len(df.columns)}")
print(df.columns.tolist())


# 3. Missing-value and whitespace audit

quality = pd.DataFrame({
    "column": df.columns,
    "missing_count": [
        int(clean[c].eq("").sum())
        for c in df.columns
    ],
    "missing_pct": [
        round(clean[c].eq("").mean() * 100, 2)
        for c in df.columns
    ],
    "whitespace_count": [
        int(df[c].ne(clean[c]).sum())
        for c in df.columns
    ],
    "unique_values": [
        clean[c].nunique()
        for c in df.columns
    ],
})

quality.to_csv(
    TABLES / "metadata_quality_audit.csv",
    index=False,
)

print("\nMETADATA QUALITY AUDIT")
print(quality.to_string(index=False))


# 4. Project identifiers

clean["project_id"] = (
    clean["LocationID"]
    .str.split(".")
    .str[0]
    .str.lstrip("0")
    .str.zfill(2)
)

project_summary = (
    clean.groupby("project_id")
    .size()
    .rename("survey_count")
    .reset_index()
)

project_summary.to_csv(
    TABLES / "project_summary.csv",
    index=False,
)

print("\nPROJECT SUMMARY")
print(project_summary.to_string(index=False))


# 5. Numerical validation

permittivity = pd.to_numeric(
    clean["Ground relative permittivity"],
    errors="coerce",
)

utility_count = pd.to_numeric(
    clean["Amount of utilities"],
    errors="coerce",
)

invalid_permittivity = (
    permittivity.isna()
    | (permittivity <= 0)
)

invalid_utility_count = (
    clean["Amount of utilities"].ne("")
    & (
        utility_count.isna()
        | (utility_count < 0)
        | (utility_count % 1 != 0)
    )
)

summary = {
    "metadata_source": metadata_path.name,
    "metadata_md5": calculate_md5(metadata_path),
    "survey_count": len(df),
    "column_count": len(df.columns),
    "unique_location_ids": int(
        clean["LocationID"].nunique()
    ),
    "duplicate_location_ids": int(
        clean["LocationID"].duplicated().sum()
    ),
    "project_count": int(
        clean["project_id"].nunique()
    ),
    "reported_utility_total": float(
        utility_count.sum()
    ),
    "missing_utility_counts": int(
        utility_count.isna().sum()
    ),
    "invalid_utility_counts": int(
        invalid_utility_count.sum()
    ),
    "invalid_permittivity": int(
        invalid_permittivity.sum()
    ),
    "permittivity_min": float(
        permittivity.min()
    ),
    "permittivity_max": float(
        permittivity.max()
    ),
    "raw_file_count": len(inventory),
    "segy_file_count": int(
        inventory["extension"]
        .isin([".sgy", ".segy"])
        .sum()
    ),
}

with (
    REPORTS / "dataset_audit_summary.json"
).open("w", encoding="utf-8") as file:

    json.dump(summary, file, indent=4)

print("\nDATASET AUDIT SUMMARY")
print("=" * 70)
print(json.dumps(summary, indent=4))

print("\nDATASET INVENTORY COMPLETED")
print(f"Outputs: {ROOT / 'outputs'}")