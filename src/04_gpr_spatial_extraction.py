from pathlib import Path
import json

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import segyio


ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw"
SPATIAL = ROOT / "data" / "processed" / "spatial"
TABLES = ROOT / "outputs" / "tables"
REPORTS = ROOT / "outputs" / "reports"
FIGURES = ROOT / "outputs" / "figures" / "spatial"

for folder in [SPATIAL, TABLES, REPORTS, FIGURES]:
    folder.mkdir(parents=True, exist_ok=True)


EXPECTED_SAMPLES = 512
NOMINAL_SPACING_M = 0.02

FIELDS = {
    "trace_sequence_line": 1,
    "trace_sequence_file": 5,
    "elevation_scalar": 69,
    "coordinate_scalar": 71,
    "source_x_raw": 73,
    "source_y_raw": 77,
    "group_x_raw": 81,
    "group_y_raw": 85,
    "coordinate_units": 89,
    "source_z_raw": 45,
    "receiver_z_raw": 41,
    "cdp_x_raw": 181,
    "cdp_y_raw": 185,
    "sample_interval_raw": 117,
    "samples_per_trace": 115,
}


def apply_segy_scalar(values, scalars):

    values = np.asarray(values, dtype=np.float64)
    scalars = np.asarray(scalars, dtype=np.float64)

    factors = np.ones_like(scalars)

    positive = scalars > 0
    negative = scalars < 0

    factors[positive] = scalars[positive]

    factors[negative] = (
        1.0 / np.abs(scalars[negative])
    )

    return values * factors


def extract_headers(path):

    with segyio.open(
        str(path),
        mode="r",
        ignore_geometry=True,
        strict=False,
        endian="little",
    ) as f:

        if len(f.samples) != EXPECTED_SAMPLES:
            raise ValueError("Unexpected sample count.")

        if int(f.bin[segyio.BinField.Format]) != 3:
            raise ValueError("Unexpected sample format.")

        headers = {}

        for name, field in FIELDS.items():

            headers[name] = np.asarray(
                f.attributes(field)[:],
                dtype=np.int64,
            )

        binary_interval = int(
            f.bin[segyio.BinField.Interval]
        )

        measurement_system = int(f.bin[3255])

    return (
        pd.DataFrame(headers),
        binary_interval,
        measurement_system,
    )


def calculate_steps(x, y):

    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)

    if len(x) < 2:
        return np.array([], dtype=float)

    return np.hypot(
        np.diff(x),
        np.diff(y),
    )


def coordinate_statistics(x, y):

    steps = calculate_steps(x, y)

    if steps.size == 0:

        return {
            "length_native": 0.0,
            "median_step_native": None,
            "mean_step_native": None,
            "maximum_step_native": None,
            "zero_step_count": 0,
        }

    return {
        "length_native": float(steps.sum()),
        "median_step_native": float(
            np.median(steps)
        ),
        "mean_step_native": float(
            steps.mean()
        ),
        "maximum_step_native": float(
            steps.max()
        ),
        "zero_step_count": int(
            np.count_nonzero(steps == 0)
        ),
    }


def plot_profile_coordinates(
    frame,
    prefix,
    output_path,
):

    sx = frame["source_x_scaled"].to_numpy()
    sy = frame["source_y_scaled"].to_numpy()

    cx = frame["cdp_x_scaled"].to_numpy()
    cy = frame["cdp_y_scaled"].to_numpy()

    fig, axes = plt.subplots(
        1,
        2,
        figsize=(13, 6),
    )

    datasets = [
        (sx, sy, "Source coordinates"),
        (cx, cy, "CDP coordinates"),
    ]

    for ax, (x, y, title) in zip(
        axes,
        datasets,
    ):

        ax.plot(
            x,
            y,
            linewidth=1.0,
        )

        ax.scatter(
            x[0],
            y[0],
            marker="o",
            s=65,
            label="Start",
        )

        ax.scatter(
            x[-1],
            y[-1],
            marker="x",
            s=65,
            label="End",
        )

        ax.set_title(title)
        ax.set_xlabel("Scaled X - native units")
        ax.set_ylabel("Scaled Y - native units")
        ax.set_aspect("equal", adjustable="datalim")
        ax.ticklabel_format(
            style="plain",
            useOffset=False,
        )
        ax.grid(alpha=0.25)
        ax.legend()

    fig.suptitle(
        f"{prefix} - CRS unverified"
    )

    fig.tight_layout()

    fig.savefig(
        output_path,
        dpi=180,
        bbox_inches="tight",
    )

    plt.close(fig)


files = sorted(
    p for p in RAW.rglob("*")
    if p.is_file()
    and p.suffix.lower() in {".sgy", ".segy"}
)

if not files:
    raise RuntimeError("No SEG-Y files found.")


records = []
all_traces = []
errors = []

print("\nGPR SPATIAL EXTRACTION")
print("=" * 75)
print(f"Files discovered: {len(files)}")


for index, path in enumerate(files, start=1):

    location_id = path.parent.parent.name
    profile_id = path.stem

    prefix = f"{location_id}_{profile_id}"

    print(f"\n[{index}/{len(files)}] {prefix}")

    try:

        (
            frame,
            binary_interval,
            measurement_system,
        ) = extract_headers(path)

        trace_count = len(frame)

        if trace_count == 0:
            raise ValueError("No traces found.")

        frame.insert(
            0, "location_id", location_id
        )

        frame.insert(
            1, "profile_id", profile_id
        )

        frame.insert(
            2, "trace_index", np.arange(trace_count)
        )

        frame["nominal_distance_m"] = (
            frame["trace_index"]
            * NOMINAL_SPACING_M
        )

        for field in [
            "source_x",
            "source_y",
            "group_x",
            "group_y",
            "cdp_x",
            "cdp_y",
        ]:

            frame[f"{field}_scaled"] = (
                apply_segy_scalar(
                    frame[f"{field}_raw"],
                    frame["coordinate_scalar"],
                )
            )

        for field in [
            "source_z",
            "receiver_z",
        ]:

            frame[f"{field}_scaled"] = (
                apply_segy_scalar(
                    frame[f"{field}_raw"],
                    frame["elevation_scalar"],
                )
            )

        sx = frame["source_x_scaled"].to_numpy()
        sy = frame["source_y_scaled"].to_numpy()

        cx = frame["cdp_x_scaled"].to_numpy()
        cy = frame["cdp_y_scaled"].to_numpy()

        source_steps = calculate_steps(sx, sy)
        cdp_steps = calculate_steps(cx, cy)

        frame["source_step_native"] = np.r_[
            np.nan, source_steps
        ]

        frame["cdp_step_native"] = np.r_[
            np.nan, cdp_steps
        ]

        frame["source_distance_native"] = np.r_[
            0.0, np.cumsum(source_steps)
        ]

        frame["cdp_distance_native"] = np.r_[
            0.0, np.cumsum(cdp_steps)
        ]

        frame["source_cdp_difference_native"] = (
            np.hypot(sx - cx, sy - cy)
        )

        frame["source_xy_zero_flag"] = (
            (sx == 0) | (sy == 0)
        )

        frame["crs_status"] = "Unverified"

        frame["binary_interval_raw"] = (
            binary_interval
        )

        frame["measurement_system_code"] = (
            measurement_system
        )

        source_stats = coordinate_statistics(
            sx, sy
        )

        cdp_stats = coordinate_statistics(
            cx, cy
        )

        record = {
            "location_id": location_id,
            "profile_id": profile_id,
            "relative_path": (
                path.relative_to(ROOT).as_posix()
            ),
            "trace_count": trace_count,
            "nominal_length_m": (
                (trace_count - 1)
                * NOMINAL_SPACING_M
            ),
            "coordinate_scalar_values": (
                json.dumps(
                    sorted(
                        frame[
                            "coordinate_scalar"
                        ].unique().tolist()
                    )
                )
            ),
            "elevation_scalar_values": (
                json.dumps(
                    sorted(
                        frame[
                            "elevation_scalar"
                        ].unique().tolist()
                    )
                )
            ),
            "coordinate_unit_codes": (
                json.dumps(
                    sorted(
                        frame[
                            "coordinate_units"
                        ].unique().tolist()
                    )
                )
            ),
            "measurement_system_code": (
                measurement_system
            ),
            "binary_interval_raw": (
                binary_interval
            ),
            "trace_interval_values": (
                json.dumps(
                    sorted(
                        frame[
                            "sample_interval_raw"
                        ].unique().tolist()
                    )
                )
            ),
            "source_x_min": float(sx.min()),
            "source_x_max": float(sx.max()),
            "source_y_min": float(sy.min()),
            "source_y_max": float(sy.max()),
            "cdp_x_min": float(cx.min()),
            "cdp_x_max": float(cx.max()),
            "cdp_y_min": float(cy.min()),
            "cdp_y_max": float(cy.max()),
            "source_z_min": float(
                frame["source_z_scaled"].min()
            ),
            "source_z_max": float(
                frame["source_z_scaled"].max()
            ),
            "source_xy_zero_count": int(
                frame["source_xy_zero_flag"].sum()
            ),
            "source_unique_xy": int(
                frame[
                    [
                        "source_x_scaled",
                        "source_y_scaled",
                    ]
                ].drop_duplicates().shape[0]
            ),
            "source_cdp_mean_difference": float(
                frame[
                    "source_cdp_difference_native"
                ].mean()
            ),
            "source_cdp_max_difference": float(
                frame[
                    "source_cdp_difference_native"
                ].max()
            ),
            "crs_status": "Unverified",
        }

        record.update({
            f"source_{key}": value
            for key, value in source_stats.items()
        })

        record.update({
            f"cdp_{key}": value
            for key, value in cdp_stats.items()
        })

        location_dir = SPATIAL / location_id
        figure_dir = FIGURES / location_id

        location_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        figure_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        frame.to_csv(
            location_dir
            / f"{prefix}_coordinates.csv",
            index=False,
        )

        plot_profile_coordinates(
            frame,
            prefix,
            figure_dir
            / f"{prefix}_coordinates.png",
        )

        records.append(record)
        all_traces.append(frame)

        print(f"Traces: {trace_count}")

        print(
            "Coordinate scalars:",
            record["coordinate_scalar_values"],
        )

        print(
            "Coordinate units:",
            record["coordinate_unit_codes"],
        )

        print(
            "Measurement system:",
            measurement_system,
        )

        print(
            "Source X range:",
            f"{sx.min():.8f} to {sx.max():.8f}",
        )

        print(
            "Source Y range:",
            f"{sy.min():.8f} to {sy.max():.8f}",
        )

        print(
            "Nominal length (m):",
            f"{record['nominal_length_m']:.4f}",
        )

        print(
            "Source length (native):",
            f"{source_stats['length_native']:.8f}",
        )

        print(
            "CDP length (native):",
            f"{cdp_stats['length_native']:.8f}",
        )

        print(
            "Source median step (native):",
            source_stats["median_step_native"],
        )

        print(
            "Source-CDP mean difference:",
            record["source_cdp_mean_difference"],
        )

        print("Spatial extraction completed.")

    except Exception as exc:

        errors.append({
            "file": path.relative_to(
                ROOT
            ).as_posix(),
            "error_type": type(exc).__name__,
            "error": str(exc),
        })

        print(f"ERROR: {exc}")


profiles = pd.DataFrame(records)

profiles.to_csv(
    TABLES / "gpr_spatial_profile_audit.csv",
    index=False,
)

pd.DataFrame(
    errors,
    columns=[
        "file",
        "error_type",
        "error",
    ],
).to_csv(
    TABLES / "gpr_spatial_errors.csv",
    index=False,
)


summary = {
    "discovered_files": len(files),
    "successful_files": len(records),
    "failed_files": len(errors),
    "coordinate_reference_system": "Unverified",
    "coordinate_distance_units": "Native units",
    "nominal_trace_spacing_m": NOMINAL_SPACING_M,
}


if all_traces:

    combined = pd.concat(
        all_traces,
        ignore_index=True,
    )

    combined.to_csv(
        SPATIAL / "all_trace_coordinates.csv",
        index=False,
    )

    summary.update({
        "total_traces": int(len(combined)),
        "coordinate_scalars": sorted(
            combined[
                "coordinate_scalar"
            ].unique().tolist()
        ),
        "elevation_scalars": sorted(
            combined[
                "elevation_scalar"
            ].unique().tolist()
        ),
        "coordinate_unit_codes": sorted(
            combined[
                "coordinate_units"
            ].unique().tolist()
        ),
        "measurement_system_codes": sorted(
            combined[
                "measurement_system_code"
            ].unique().tolist()
        ),
        "binary_interval_values": sorted(
            combined[
                "binary_interval_raw"
            ].unique().tolist()
        ),
        "source_x_min": float(
            combined["source_x_scaled"].min()
        ),
        "source_x_max": float(
            combined["source_x_scaled"].max()
        ),
        "source_y_min": float(
            combined["source_y_scaled"].min()
        ),
        "source_y_max": float(
            combined["source_y_scaled"].max()
        ),
        "source_xy_zero_count": int(
            combined["source_xy_zero_flag"].sum()
        ),
        "source_cdp_identical_count": int(
            (
                combined[
                    "source_cdp_difference_native"
                ] == 0
            ).sum()
        ),
        "total_nominal_length_m": float(
            profiles["nominal_length_m"].sum()
        ),
        "total_source_length_native": float(
            profiles["source_length_native"].sum()
        ),
        "total_cdp_length_native": float(
            profiles["cdp_length_native"].sum()
        ),
    })


(REPORTS / "gpr_spatial_report.json").write_text(
    json.dumps(summary, indent=4),
    encoding="utf-8",
)


print("\nGPR SPATIAL SUMMARY")
print("=" * 75)
print(json.dumps(summary, indent=4))

print("\nGPR SPATIAL EXTRACTION COMPLETED")
print(f"Spatial data: {SPATIAL}")
print(f"Figures: {FIGURES}")