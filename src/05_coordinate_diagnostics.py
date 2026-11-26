from pathlib import Path
import json

import numpy as np
import pandas as pd
import segyio


ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw"
TABLES = ROOT / "outputs" / "tables"
REPORTS = ROOT / "outputs" / "reports"

TABLES.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

INPUT = (
    ROOT / "data" / "processed" / "spatial"
    / "all_trace_coordinates.csv"
)

df = pd.read_csv(
    INPUT,
    dtype={"location_id": str},
)

records = []

print("\nCOORDINATE ENCODING DIAGNOSTICS")
print("=" * 75)


for (location, profile), group in df.groupby(
    ["location_id", "profile_id"],
    sort=False,
):

    group = group.sort_values("trace_index")

    x = group["source_x_scaled"].to_numpy()
    y = group["source_y_scaled"].to_numpy()

    dx = np.diff(x)
    dy = np.diff(y)

    steps = np.hypot(dx, dy)

    nominal_length = float(
        group["nominal_distance_m"].max()
    )

    native_length = float(steps.sum())

    unique_xy = len(
        group[
            ["source_x_scaled", "source_y_scaled"]
        ].drop_duplicates()
    )

    longitude_candidate = x / 3600.0
    latitude_candidate = y / 3600.0

    arcsec_valid = bool(
        np.all(np.abs(longitude_candidate) <= 180)
        and np.all(np.abs(latitude_candidate) <= 90)
    )

    endpoint_distance = float(
        np.hypot(
            x[-1] - x[0],
            y[-1] - y[0],
        )
    )

    record = {
        "location_id": location,
        "profile_id": profile,
        "trace_count": len(group),
        "unique_source_positions": unique_xy,
        "repeated_position_pct": (
            100 * (1 - unique_xy / len(group))
        ),
        "zero_step_count": int(
            np.count_nonzero(steps == 0)
        ),
        "zero_step_pct": (
            100 * np.mean(steps == 0)
            if steps.size else 0.0
        ),
        "nominal_length_m": nominal_length,
        "native_path_length": native_length,
        "native_endpoint_distance": endpoint_distance,
        "nominal_to_native_ratio": (
            nominal_length / native_length
            if native_length > 0 else np.nan
        ),
        "arcsecond_conversion_valid": arcsec_valid,
        "longitude_candidate_min": float(
            longitude_candidate.min()
        ),
        "longitude_candidate_max": float(
            longitude_candidate.max()
        ),
        "latitude_candidate_min": float(
            latitude_candidate.min()
        ),
        "latitude_candidate_max": float(
            latitude_candidate.max()
        ),
        "crs_status": "Unverified",
        "cdp_status": "Excluded pending validation",
    }

    records.append(record)

    print(f"\n{location}_{profile}")

    print(
        f"Unique positions: "
        f"{unique_xy}/{len(group)}"
    )

    print(
        f"Zero steps: "
        f"{record['zero_step_pct']:.2f}%"
    )

    print(
        f"Nominal/native ratio: "
        f"{record['nominal_to_native_ratio']:.4f}"
    )

    print(
        f"Standard arcsecond conversion valid: "
        f"{arcsec_valid}"
    )


results = pd.DataFrame(records)

results.to_csv(
    TABLES / "coordinate_encoding_diagnostics.csv",
    index=False,
)


# Inspect original SEG-Y textual and binary headers.

files = sorted(
    p for p in RAW.rglob("*")
    if p.is_file()
    and p.suffix.lower() in {".sgy", ".segy"}
)

header_lines = []
header_records = []

for path in files:

    relative_path = path.relative_to(ROOT).as_posix()

    with segyio.open(
        str(path),
        mode="r",
        ignore_geometry=True,
        strict=False,
        endian="little",
    ) as f:

        text_header = segyio.tools.wrap(f.text[0])

        header_lines.extend([
            "=" * 75,
            relative_path,
            "=" * 75,
            text_header,
            "",
        ])

        header_records.append({
            "file": relative_path,
            "trace_count": int(f.tracecount),
            "binary_sample_interval": int(
                f.bin[segyio.BinField.Interval]
            ),
            "binary_sample_count": int(
                f.bin[segyio.BinField.Samples]
            ),
            "format_code": int(
                f.bin[segyio.BinField.Format]
            ),
            "measurement_system": int(f.bin[3255]),
            "first_source_x_raw": int(
                f.header[0][73]
            ),
            "first_source_y_raw": int(
                f.header[0][77]
            ),
            "first_coordinate_scalar": int(
                f.header[0][71]
            ),
            "first_coordinate_units": int(
                f.header[0][89]
            ),
            "first_cdp_x_raw": int(
                f.header[0][181]
            ),
            "first_cdp_y_raw": int(
                f.header[0][185]
            ),
        })


(REPORTS / "segy_textual_headers.txt").write_text(
    "\n".join(header_lines),
    encoding="utf-8",
)

pd.DataFrame(header_records).to_csv(
    TABLES / "coordinate_header_diagnostics.csv",
    index=False,
)


# Inventory reference images.

image_records = []

for path in sorted(RAW.rglob("*")):

    if path.is_file() and path.suffix.lower() in {
        ".png", ".jpg", ".jpeg", ".tif", ".tiff"
    }:

        image_records.append({
            "filename": path.name,
            "relative_path": (
                path.relative_to(ROOT).as_posix()
            ),
            "size_bytes": path.stat().st_size,
        })


pd.DataFrame(image_records).to_csv(
    TABLES / "reference_image_inventory.csv",
    index=False,
)


summary = {
    "profiles_analyzed": len(results),
    "total_traces": int(
        results["trace_count"].sum()
    ),
    "total_unique_positions_per_profile": int(
        results["unique_source_positions"].sum()
    ),
    "total_zero_steps": int(
        results["zero_step_count"].sum()
    ),
    "profiles_with_valid_arcsecond_conversion": int(
        results["arcsecond_conversion_valid"].sum()
    ),
    "profiles_with_invalid_arcsecond_conversion": int(
        (~results["arcsecond_conversion_valid"]).sum()
    ),
    "nominal_to_native_ratio_min": float(
        results["nominal_to_native_ratio"].min()
    ),
    "nominal_to_native_ratio_max": float(
        results["nominal_to_native_ratio"].max()
    ),
    "nominal_to_native_ratio_median": float(
        results["nominal_to_native_ratio"].median()
    ),
    "reference_images_found": len(image_records),
    "absolute_crs_verified": False,
    "cdp_coordinates_accepted": False,
    "time_interval_hypothesis": {
        "raw_value": 98,
        "candidate_unit": "picoseconds",
        "candidate_dt_ns": 0.098,
        "candidate_window_ns": 512 * 0.098,
        "verified": False,
    },
}


(REPORTS / "coordinate_diagnostics_report.json").write_text(
    json.dumps(summary, indent=4),
    encoding="utf-8",
)


print("\nREFERENCE IMAGE INVENTORY")
print("=" * 75)

for record in image_records:
    print(record["relative_path"])


print("\nCOORDINATE DIAGNOSTICS SUMMARY")
print("=" * 75)
print(json.dumps(summary, indent=4))

print("\nDIAGNOSTICS COMPLETED")