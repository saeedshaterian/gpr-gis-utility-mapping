from pathlib import Path
import json
import re

import numpy as np
import pandas as pd
import segyio


ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw"
TABLES = ROOT / "outputs" / "tables"
REPORTS = ROOT / "outputs" / "reports"
STANDARD = ROOT / "data" / "processed" / "standardized"

for folder in [TABLES, REPORTS, STANDARD]:
    folder.mkdir(parents=True, exist_ok=True)


C_M_NS = 0.299792458
TRACE_SPACING_M = 0.02
EXPECTED_SAMPLES = 512


def extract_pattern(text, pattern):

    match = re.search(
        pattern,
        text,
        flags=re.IGNORECASE,
    )

    return match.group(1).strip() if match else None


def extract_metadata(text):

    epsilon = extract_pattern(
        text,
        r"\bE\s*=\s*(\d+(?:\.\d+)?)",
    )

    time_range = extract_pattern(
        text,
        r"Time range:\s*(\d+(?:\.\d+)?)\s*ns",
    )

    stacking = extract_pattern(
        text,
        r"Stacking:\s*(\d+)",
    )

    return {
        "software_version": extract_pattern(
            text,
            r"RadarMap\s+([\d.]+)",
        ),
        "control_unit": extract_pattern(
            text,
            r"Control unit:\s*([^\r\n]+)",
        ),
        "unit_type": extract_pattern(
            text,
            r"Unit type:\s*([^\r\n]+)",
        ),
        "sounding_medium": extract_pattern(
            text,
            r"Sounding medium:\s*([^\r\n]+)",
        ),
        "relative_permittivity": (
            float(epsilon) if epsilon else None
        ),
        "documented_time_range_ns": (
            float(time_range) if time_range else None
        ),
        "stacking": (
            int(stacking) if stacking else None
        ),
        "picosecond_unit_confirmed": (
            "PICOseconds" in text
        ),
        "mark_definition_present": (
            "239 and 240" in text
        ),
    }


def extract_trace_marks(
    path,
    trace_count,
    sample_count,
    extended_headers,
):

    records = []

    if extended_headers < 0:
        raise ValueError(
            "Variable extended headers unsupported."
        )

    first_trace = (
        3600 + extended_headers * 3200
    )

    trace_size = 240 + sample_count * 2

    expected_size = (
        first_trace + trace_count * trace_size
    )

    if path.stat().st_size != expected_size:
        raise ValueError(
            "Unexpected SEG-Y file size; "
            "cannot safely extract trace marks."
        )

    with path.open("rb") as stream:

        for index in range(trace_count):

            offset = (
                first_trace + index * trace_size
            )

            stream.seek(offset)

            header = stream.read(240)

            if len(header) != 240:
                raise ValueError(
                    "Incomplete trace header."
                )

            marker_bytes = header[236:238]

            mark_value = int.from_bytes(
                header[238:240],
                byteorder="little",
                signed=False,
            )

            indicator_valid = (
                marker_bytes == b"\x55\x55"
            )

            records.append({
                "trace_index": index,
                "nominal_distance_m": (
                    index * TRACE_SPACING_M
                ),
                "marker_hex": marker_bytes.hex(),
                "indicator_valid": indicator_valid,
                "raw_mark_value": mark_value,
                "valid_positive_mark": (
                    indicator_valid
                    and mark_value > 0
                ),
            })

    return pd.DataFrame(records)


files = sorted(
    p for p in RAW.rglob("*")
    if p.is_file()
    and p.suffix.lower() in {".sgy", ".segy"}
)

if not files:
    raise RuntimeError("No SEG-Y files found.")


records = []
all_marks = []
all_axes = []
errors = []

print("\nRADARMAP METADATA STANDARDIZATION")
print("=" * 75)


for index, path in enumerate(files, start=1):

    location = path.parent.parent.name
    profile = path.stem
    prefix = f"{location}_{profile}"

    print(f"\n[{index}/{len(files)}] {prefix}")

    try:

        with path.open("rb") as stream:
            raw_text = stream.read(3200)

        text = raw_text.decode(
            "ascii",
            errors="replace",
        )

        metadata = extract_metadata(text)

        with segyio.open(
            str(path),
            mode="r",
            ignore_geometry=True,
            strict=False,
            endian="little",
        ) as f:

            trace_count = int(f.tracecount)
            sample_count = int(len(f.samples))

            format_code = int(
                f.bin[segyio.BinField.Format]
            )

            interval_raw = int(
                f.bin[segyio.BinField.Interval]
            )

            extended_headers = int(f.ext_headers)

        if sample_count != EXPECTED_SAMPLES:
            raise ValueError(
                "Unexpected sample count."
            )

        if format_code != 3:
            raise ValueError(
                "Expected signed Int16 samples."
            )

        if interval_raw <= 0:
            raise ValueError(
                "Invalid sample interval."
            )

        if not metadata["picosecond_unit_confirmed"]:
            raise ValueError(
                "Time unit not confirmed by header."
            )

        dt_ns = interval_raw / 1000.0

        epsilon = metadata[
            "relative_permittivity"
        ]

        if epsilon is not None and epsilon > 0:

            velocity = (
                C_M_NS / np.sqrt(epsilon)
            )

        else:
            velocity = None

        sample_indices = np.arange(
            sample_count
        )

        time_ns = sample_indices * dt_ns

        if velocity is not None:

            depth_m = (
                velocity * time_ns / 2.0
            )

        else:

            depth_m = np.full(
                sample_count,
                np.nan,
            )

        axes = pd.DataFrame({
            "location_id": location,
            "profile_id": profile,
            "sample_index": sample_indices,
            "record_time_ns": time_ns,
            "theoretical_depth_m": depth_m,
            "time_zero_corrected": False,
        })

        marks = extract_trace_marks(
            path,
            trace_count,
            sample_count,
            extended_headers,
        )

        marks.insert(
            0, "location_id", location
        )

        marks.insert(
            1, "profile_id", profile
        )

        valid_marks = marks[
            marks["valid_positive_mark"]
        ]

        documented_range = metadata[
            "documented_time_range_ns"
        ]

        record = {
            "location_id": location,
            "profile_id": profile,
            "source_file": (
                path.relative_to(ROOT).as_posix()
            ),
            "byte_order": "little",
            "sample_format": "signed_int16",
            "trace_count": trace_count,
            "samples_per_trace": sample_count,
            "sample_interval_ps": interval_raw,
            "sample_interval_ns": dt_ns,
            "sampling_window_ns": (
                sample_count * dt_ns
            ),
            "last_sample_time_ns": float(
                time_ns[-1]
            ),
            "nominal_trace_spacing_m": (
                TRACE_SPACING_M
            ),
            "nominal_profile_length_m": (
                (trace_count - 1)
                * TRACE_SPACING_M
            ),
            "velocity_m_ns": (
                float(velocity)
                if velocity is not None
                else None
            ),
            "theoretical_depth_step_m": (
                float(velocity * dt_ns / 2)
                if velocity is not None
                else None
            ),
            "last_sample_theoretical_depth_m": (
                float(depth_m[-1])
                if velocity is not None
                else None
            ),
            "time_window_difference_pct": (
                100.0
                * (
                    sample_count * dt_ns
                    - documented_range
                )
                / documented_range
                if documented_range
                else None
            ),
            "valid_marker_indicators": int(
                marks["indicator_valid"].sum()
            ),
            "positive_mark_count": len(
                valid_marks
            ),
            "unique_positive_marks": sorted(
                valid_marks[
                    "raw_mark_value"
                ].unique().tolist()
            ),
            "absolute_crs_verified": False,
            "time_zero_corrected": False,
            "depth_status": "Theoretical",
            **metadata,
        }

        location_dir = STANDARD / location

        location_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        axes.to_csv(
            location_dir
            / f"{prefix}_time_depth_axis.csv",
            index=False,
        )

        marks.to_csv(
            location_dir
            / f"{prefix}_trace_marks.csv",
            index=False,
        )

        (location_dir / f"{prefix}_metadata.json").write_text(
            json.dumps(
                record,
                indent=4,
                allow_nan=False,
            ),
            encoding="utf-8",
        )

        records.append(record)
        all_marks.append(marks)
        all_axes.append(axes)

        print(
            "Software:",
            metadata["software_version"],
        )

        print(
            "Permittivity:",
            epsilon,
        )

        print(
            "Sample interval (ns):",
            dt_ns,
        )

        print(
            "Last sample time (ns):",
            f"{time_ns[-1]:.4f}",
        )

        print(
            "Velocity (m/ns):",
            velocity,
        )

        print(
            "Valid positive marks:",
            len(valid_marks),
        )

        print(
            "Unique mark values:",
            record["unique_positive_marks"],
        )

        print("Standardization completed.")

    except Exception as exc:

        errors.append({
            "profile": prefix,
            "error_type": type(exc).__name__,
            "error": str(exc),
        })

        print(f"ERROR: {exc}")


pd.DataFrame(records).to_csv(
    TABLES / "standardized_profile_metadata.csv",
    index=False,
)

pd.DataFrame(
    errors,
    columns=[
        "profile",
        "error_type",
        "error",
    ],
).to_csv(
    TABLES / "radarmap_metadata_errors.csv",
    index=False,
)


summary = {
    "discovered_profiles": len(files),
    "standardized_profiles": len(records),
    "failed_profiles": len(errors),
    "absolute_crs_verified": False,
    "depth_model": (
        "Homogeneous dielectric medium; "
        "no time-zero or antenna-height correction"
    ),
}


if all_marks:

    combined_marks = pd.concat(
        all_marks,
        ignore_index=True,
    )

    combined_marks.to_csv(
        STANDARD / "all_trace_marks.csv",
        index=False,
    )

    positive_marks = combined_marks[
        combined_marks["valid_positive_mark"]
    ]

    positive_marks.to_csv(
        TABLES / "positive_field_marks.csv",
        index=False,
    )

    summary.update({
        "total_traces": len(combined_marks),
        "valid_marker_indicators": int(
            combined_marks[
                "indicator_valid"
            ].sum()
        ),
        "positive_field_marks": len(
            positive_marks
        ),
        "profiles_with_positive_marks": sum(
            r["positive_mark_count"] > 0
            for r in records
        ),
        "profiles_with_confirmed_time_unit": sum(
            r["picosecond_unit_confirmed"]
            for r in records
        ),
        "profiles_with_permittivity": sum(
            r["relative_permittivity"] is not None
            for r in records
        ),
        "sample_intervals_ns": sorted({
            r["sample_interval_ns"]
            for r in records
        }),
        "relative_permittivity_values": sorted({
            r["relative_permittivity"]
            for r in records
            if r["relative_permittivity"] is not None
        }),
    })


if all_axes:

    pd.concat(
        all_axes,
        ignore_index=True,
    ).to_csv(
        STANDARD / "all_time_depth_axes.csv",
        index=False,
    )


(REPORTS / "radarmap_metadata_summary.json").write_text(
    json.dumps(
        summary,
        indent=4,
        allow_nan=False,
    ),
    encoding="utf-8",
)


print("\nSTANDARDIZATION SUMMARY")
print("=" * 75)
print(json.dumps(summary, indent=4))

print("\nRADARMAP METADATA COMPLETED")