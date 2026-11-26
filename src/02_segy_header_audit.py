from pathlib import Path
import json

import numpy as np
import pandas as pd
import segyio


ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw"
TABLES = ROOT / "outputs" / "tables"
REPORTS = ROOT / "outputs" / "reports"

HEADER_DIR = REPORTS / "segy_headers"

for folder in [TABLES, REPORTS, HEADER_DIR]:
    folder.mkdir(parents=True, exist_ok=True)


EXPECTED_SAMPLES = 512
TRACE_SPACING_M = 0.02
TIME_WINDOW_NS = 50.0
ANTENNA_FREQUENCY_MHZ = 500


files = sorted(
    p for p in RAW.rglob("*")
    if p.is_file()
    and p.suffix.lower() in {".sgy", ".segy"}
)

if not files:
    raise RuntimeError("No SEG-Y files found.")


TRACE_FIELDS = {
    "trace_sequence_line": 1,
    "trace_sequence_file": 5,
    "field_record": 9,
    "coordinate_scalar": 71,
    "elevation_scalar": 69,
    "source_x": 73,
    "source_y": 77,
    "group_x": 81,
    "group_y": 85,
    "coordinate_units": 89,
    "receiver_elevation": 41,
    "source_elevation": 45,
    "samples_per_trace": 115,
    "sample_interval_raw": 117,
    "cdp_x": 181,
    "cdp_y": 185,
}


def read_trace_field(segy_file, field):
    return np.asarray(
        segy_file.attributes(field)[:]
    )


def summarize_field(values):
    values = np.asarray(values)

    return {
        "min": int(values.min()),
        "max": int(values.max()),
        "unique_count": int(
            np.unique(values).size
        ),
        "nonzero_count": int(
            np.count_nonzero(values)
        ),
        "first_values": values[:10].tolist(),
    }


records = []
errors = []

print("\nSEG-Y HEADER AND SIGNAL AUDIT")
print("=" * 75)
print(f"Files discovered: {len(files)}")


for index, path in enumerate(files, start=1):

    relative_path = path.relative_to(ROOT)

    print(
        f"\n[{index}/{len(files)}] "
        f"{relative_path}"
    )

    try:
        with segyio.open(
            str(path),
            mode="r",
            ignore_geometry=True,
            strict=False,
            endian="little",
        ) as f:

            trace_count = int(f.tracecount)
            sample_count = int(len(f.samples))

            if trace_count <= 0:
                raise ValueError(
                    "Invalid trace count."
                )

            if sample_count != EXPECTED_SAMPLES:
                raise ValueError(
                    f"Unexpected sample count: "
                    f"{sample_count}; "
                    f"expected {EXPECTED_SAMPLES}."
                )

            if int(f.bin[segyio.BinField.Format]) != 3:
                raise ValueError(
                    "Unexpected sample format code; "
                    "expected format 3 for this test."
                )

            amplitudes = np.asarray(
                f.trace.raw[:],
                dtype=np.float64,
            )

            finite_mask = np.isfinite(amplitudes)
            finite_values = amplitudes[finite_mask]

            if finite_values.size == 0:
                raise ValueError(
                    "No finite amplitude values."
                )

            headers = {}

            for name, field in TRACE_FIELDS.items():

                values = read_trace_field(
                    f, field
                )

                headers[name] = summarize_field(
                    values
                )
            binary_interval = int(
                f.bin[segyio.BinField.Interval]
            )

            binary_samples = int(
                f.bin[segyio.BinField.Samples]
            )

            sample_format = int(
                f.bin[segyio.BinField.Format]
            )

            record = {
                "relative_path": (
                    relative_path.as_posix()
                ),
                "filename": path.name,
                "trace_count": trace_count,
                "sample_count": sample_count,
                "binary_sample_count": (
                    binary_samples
                ),
                "sample_count_matches_expected": (
                    sample_count == EXPECTED_SAMPLES
                ),
                "binary_sample_interval_raw": (
                    binary_interval
                ),
                "sample_format_code": (
                    sample_format
                ),
                "nominal_trace_spacing_m": (
                    TRACE_SPACING_M
                ),
                "nominal_time_window_ns": (
                    TIME_WINDOW_NS
                ),
                "nominal_profile_length_m": (
                    max(trace_count - 1, 0)
                    * TRACE_SPACING_M
                ),
                "amplitude_min": float(
                    finite_values.min()
                ),
                "amplitude_max": float(
                    finite_values.max()
                ),
                "amplitude_mean": float(
                    finite_values.mean()
                ),
                "amplitude_std": float(
                    finite_values.std()
                ),
                "nonfinite_samples": int(
                    (~finite_mask).sum()
                ),
                "zero_samples": int(
                    np.count_nonzero(
                        amplitudes == 0
                    )
                ),
                "source_x_nonzero": (
                    headers["source_x"]
                    ["nonzero_count"]
                ),
                "source_y_nonzero": (
                    headers["source_y"]
                    ["nonzero_count"]
                ),
                "group_x_nonzero": (
                    headers["group_x"]
                    ["nonzero_count"]
                ),
                "group_y_nonzero": (
                    headers["group_y"]
                    ["nonzero_count"]
                ),
                "cdp_x_nonzero": (
                    headers["cdp_x"]
                    ["nonzero_count"]
                ),
                "cdp_y_nonzero": (
                    headers["cdp_y"]
                    ["nonzero_count"]
                ),
            }

            records.append(record)

            header_output = {
                "file": relative_path.as_posix(),
                "binary_header": {
                    "sample_interval_raw": (
                        binary_interval
                    ),
                    "samples": binary_samples,
                    "format_code": sample_format,
                },
                "trace_headers": headers,
                "coordinate_reference_system": (
                    "Unverified"
                ),
                "time_axis_units": "Unverified",
            }

            prefix = (
                relative_path
                .with_suffix("")
                .as_posix()
                .replace("/", "__")
            )

            json_path = (
                HEADER_DIR
                / f"{prefix}_headers.json"
            )

            json_path.write_text(
                json.dumps(
                    header_output,
                    indent=4,
                ),
                encoding="utf-8",
            )

            text_header = segyio.tools.wrap(
                f.text[0]
            )

            text_path = (
                HEADER_DIR
                / f"{prefix}_text_header.txt"
            )

            text_path.write_text(
                text_header,
                encoding="utf-8",
            )

            print(
                f"Traces: {trace_count} | "
                f"Samples: {sample_count}"
            )

            print(
                f"Amplitude range: "
                f"{finite_values.min():.3f} "
                f"to "
                f"{finite_values.max():.3f}"
            )

            print(
                f"Source XY nonzero: "
                f"{record['source_x_nonzero']}, "
                f"{record['source_y_nonzero']}"
            )

    except Exception as exc:

        errors.append({
            "relative_path": (
                relative_path.as_posix()
            ),
            "error_type": type(exc).__name__,
            "error": str(exc),
        })

        print(f"ERROR: {exc}")


audit = pd.DataFrame(records)

audit.to_csv(
    TABLES / "segy_signal_audit.csv",
    index=False,
)

pd.DataFrame(
    errors,
    columns=[
        "relative_path",
        "error_type",
        "error",
    ],
).to_csv(
    TABLES / "segy_read_errors.csv",
    index=False,
)


summary = {
    "discovered_files": len(files),
    "successfully_read_files": len(records),
    "failed_files": len(errors),
    "expected_samples_per_trace": (
        EXPECTED_SAMPLES
    ),
    "nominal_trace_spacing_m": (
        TRACE_SPACING_M
    ),
    "nominal_time_window_ns": TIME_WINDOW_NS,
    "antenna_frequency_mhz": (
        ANTENNA_FREQUENCY_MHZ
    ),
}


if not audit.empty:

    summary.update({
        "total_traces": int(
            audit["trace_count"].sum()
        ),
        "total_amplitude_samples": int(
            (
                audit["trace_count"]
                * audit["sample_count"]
            ).sum()
        ),
        "files_with_expected_sample_count": int(
            audit[
                "sample_count_matches_expected"
            ].sum()
        ),
        "total_nonfinite_samples": int(
            audit["nonfinite_samples"].sum()
        ),
        "files_with_nonzero_source_xy": int(
            (
                (audit["source_x_nonzero"] > 0)
                & (audit["source_y_nonzero"] > 0)
            ).sum()
        ),
        "files_with_nonzero_group_xy": int(
            (
                (audit["group_x_nonzero"] > 0)
                & (audit["group_y_nonzero"] > 0)
            ).sum()
        ),
        "files_with_nonzero_cdp_xy": int(
            (
                (audit["cdp_x_nonzero"] > 0)
                & (audit["cdp_y_nonzero"] > 0)
            ).sum()
        ),
    })


(REPORTS / "segy_audit_summary.json").write_text(
    json.dumps(summary, indent=4),
    encoding="utf-8",
)


print("\nSEG-Y AUDIT SUMMARY")
print("=" * 75)
print(json.dumps(summary, indent=4))

print("\nSEG-Y AUDIT COMPLETED")
print(f"Outputs: {ROOT / 'outputs'}")