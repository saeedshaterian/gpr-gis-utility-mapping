from pathlib import Path
import json

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import segyio

from scipy.ndimage import uniform_filter1d


ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed" / "gpr"
FIGURES = ROOT / "outputs" / "figures" / "gpr"
TABLES = ROOT / "outputs" / "tables"
REPORTS = ROOT / "outputs" / "reports"

for folder in [PROCESSED, FIGURES, TABLES, REPORTS]:
    folder.mkdir(parents=True, exist_ok=True)


# Acquisition parameters from dataset documentation

EXPECTED_SAMPLES = 512
TRACE_SPACING_M = 0.02
TIME_WINDOW_NS = 50.0
ANTENNA_FREQUENCY_MHZ = 500.0

# Provisional processing parameters

DEWOW_WINDOW = 21
GAIN_EXPONENT = 1.5
MAX_GAIN = 10.0
DISPLAY_PERCENTILE = 98.0

# Nominal time sampling convention

DT_NS = TIME_WINDOW_NS / EXPECTED_SAMPLES


def read_radargram(path):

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

        data = np.asarray(
            f.trace.raw[:],
            dtype=np.float64,
        )

    if data.ndim != 2:
        raise ValueError("Invalid radargram dimensions.")

    if not np.isfinite(data).all():
        raise ValueError("Nonfinite amplitude values.")

    return data


def signal_quality(data):

    lower_limit = data == -32768
    upper_limit = data == 32767

    limit_mask = lower_limit | upper_limit

    return {
        "amplitude_min": float(data.min()),
        "amplitude_max": float(data.max()),
        "amplitude_mean": float(data.mean()),
        "amplitude_std": float(data.std()),
        "rms_amplitude": float(
            np.sqrt(np.mean(data ** 2))
        ),
        "lower_limit_samples": int(
            lower_limit.sum()
        ),
        "upper_limit_samples": int(
            upper_limit.sum()
        ),
        "limit_samples": int(
            limit_mask.sum()
        ),
        "limit_samples_pct": float(
            100 * limit_mask.mean()
        ),
        "traces_with_limit_samples": int(
            limit_mask.any(axis=1).sum()
        ),
        "zero_samples_pct": float(
            100 * np.mean(data == 0)
        ),
    }


def remove_dc(data):

    return data - np.mean(
        data,
        axis=1,
        keepdims=True,
    )


def dewow(data, window=DEWOW_WINDOW):

    trend = uniform_filter1d(
        data,
        size=window,
        axis=1,
        mode="reflect",
    )

    return data - trend


def remove_background(data):

    background = np.mean(
        data,
        axis=0,
        keepdims=True,
    )

    return data - background


def apply_time_gain(data):

    time_ns = (
        np.arange(data.shape[1]) * DT_NS
    )

    normalized_time = (
        time_ns / TIME_WINDOW_NS
    )

    gain = 1.0 + (
        MAX_GAIN - 1.0
    ) * normalized_time ** GAIN_EXPONENT

    return data * gain[np.newaxis, :]


def rms(data):

    return float(
        np.sqrt(np.mean(data ** 2))
    )


def plot_radargram(
    data,
    title,
    output_path,
):

    trace_count, sample_count = data.shape

    distance_m = (
        np.arange(trace_count)
        * TRACE_SPACING_M
    )

    time_ns = (
        np.arange(sample_count)
        * DT_NS
    )

    limit = float(
        np.percentile(
            np.abs(data),
            DISPLAY_PERCENTILE,
        )
    )

    if limit <= 0:
        limit = 1.0

    fig, ax = plt.subplots(
        figsize=(12, 6)
    )

    image = ax.imshow(
        data.T,
        cmap="gray",
        aspect="auto",
        interpolation="nearest",
        extent=[
            distance_m[0] - TRACE_SPACING_M / 2,
            distance_m[-1] + TRACE_SPACING_M / 2,
            time_ns[-1] + DT_NS / 2,
            time_ns[0] - DT_NS / 2,
        ],
        vmin=-limit,
        vmax=limit,
    )

    ax.set_xlabel(
        "Nominal profile distance (m)"
    )

    ax.set_ylabel(
        "Nominal two-way travel time (ns)"
    )

    ax.set_title(title)

    fig.colorbar(
        image,
        ax=ax,
        label="Amplitude (arbitrary units)",
    )

    fig.tight_layout()

    fig.savefig(
        output_path,
        dpi=180,
        bbox_inches="tight",
    )

    plt.close(fig)


def plot_comparison(
    stages,
    title,
    output_path,
):

    trace_count, sample_count = (
        stages[0][1].shape
    )

    extent = [
        -TRACE_SPACING_M / 2,
        (trace_count - 0.5) * TRACE_SPACING_M,
        (sample_count - 0.5) * DT_NS,
        -DT_NS / 2,
    ]

    fig, axes = plt.subplots(
        2,
        3,
        figsize=(17, 10),
        sharex=True,
        sharey=True,
    )

    axes = axes.ravel()

    for ax, (stage_name, data) in zip(
        axes,
        stages,
    ):

        limit = float(
            np.percentile(
                np.abs(data),
                DISPLAY_PERCENTILE,
            )
        )

        if limit <= 0:
            limit = 1.0

        ax.imshow(
            data.T,
            cmap="gray",
            aspect="auto",
            interpolation="nearest",
            extent=extent,
            vmin=-limit,
            vmax=limit,
        )

        ax.set_title(
            f"{stage_name}\n"
            f"Display limit: +/- {limit:.1f}"
        )

        ax.set_xlabel(
            "Nominal distance (m)"
        )

        ax.set_ylabel(
            "Nominal TWT (ns)"
        )

    for ax in axes[len(stages):]:
        ax.axis("off")

    fig.suptitle(
        title,
        fontsize=15,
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
errors = []

print("\nGPR SIGNAL PROCESSING")
print("=" * 75)
print(f"Files discovered: {len(files)}")


for index, path in enumerate(files, start=1):

    location_id = path.parent.parent.name

    profile_id = path.stem

    prefix = f"{location_id}_{profile_id}"

    print(
        f"\n[{index}/{len(files)}] {prefix}"
    )

    try:

        raw = read_radargram(path)

        quality = signal_quality(raw)

        dc_corrected = remove_dc(raw)

        dewowed = dewow(dc_corrected)

        background_removed = remove_background(
            dewowed
        )

        gained = apply_time_gain(
            background_removed
        )

        trace_count, sample_count = raw.shape

        output_dir = PROCESSED / location_id
        figure_dir = FIGURES / location_id

        output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        figure_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        np.savez_compressed(
            output_dir / f"{prefix}_processed.npz",
            raw=raw.astype(np.int16),
            dc_corrected=dc_corrected.astype(
                np.float32
            ),
            dewowed=dewowed.astype(
                np.float32
            ),
            background_removed=(
                background_removed.astype(
                    np.float32
                )
            ),
            gained=gained.astype(
                np.float32
            ),
            nominal_distance_m=(
                np.arange(trace_count)
                * TRACE_SPACING_M
            ),
            nominal_time_ns=(
                np.arange(sample_count)
                * DT_NS
            ),
        )

        plot_radargram(
            raw,
            f"{prefix} - Raw GPR",
            figure_dir / f"{prefix}_raw.png",
        )

        plot_radargram(
            gained,
            f"{prefix} - Processed GPR",
            figure_dir / f"{prefix}_processed.png",
        )

        stages = [
            ("Raw", raw),
            ("DC removed", dc_corrected),
            ("Dewow", dewowed),
            (
                "Background removed",
                background_removed,
            ),
            ("Time gain", gained),
        ]

        plot_comparison(
            stages,
            f"{prefix} - Processing comparison",
            figure_dir / f"{prefix}_comparison.png",
        )

        record = {
            "location_id": location_id,
            "profile_id": profile_id,
            "relative_path": (
                path.relative_to(ROOT).as_posix()
            ),
            "trace_count": trace_count,
            "sample_count": sample_count,
            "nominal_length_m": (
                (trace_count - 1)
                * TRACE_SPACING_M
            ),
            **quality,
            "rms_dc_corrected": rms(
                dc_corrected
            ),
            "rms_dewow": rms(
                dewowed
            ),
            "rms_background_removed": rms(
                background_removed
            ),
            "rms_gained": rms(
                gained
            ),
        }

        records.append(record)

        print(
            f"Traces: {trace_count} | "
            f"Samples: {sample_count}"
        )

        print(
            f"Nominal length: "
            f"{record['nominal_length_m']:.2f} m"
        )

        print(
            f"Limit samples: "
            f"{quality['limit_samples']} "
            f"({quality['limit_samples_pct']:.4f}%)"
        )

        print(
            f"Raw RMS: "
            f"{quality['rms_amplitude']:.2f}"
        )

        print(
            f"Processed RMS: "
            f"{record['rms_gained']:.2f}"
        )

        print("Processing completed.")

    except Exception as exc:

        errors.append({
            "file": path.relative_to(
                ROOT
            ).as_posix(),
            "error_type": type(exc).__name__,
            "error": str(exc),
        })

        print(f"ERROR: {exc}")


results = pd.DataFrame(records)

results.to_csv(
    TABLES / "gpr_processing_summary.csv",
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
    TABLES / "gpr_processing_errors.csv",
    index=False,
)


summary = {
    "discovered_files": len(files),
    "processed_files": len(records),
    "failed_files": len(errors),
    "processing_parameters": {
        "trace_spacing_m": TRACE_SPACING_M,
        "nominal_time_window_ns": TIME_WINDOW_NS,
        "nominal_dt_ns": DT_NS,
        "dewow_window_samples": DEWOW_WINDOW,
        "dewow_window_ns": (
            DEWOW_WINDOW * DT_NS
        ),
        "gain_exponent": GAIN_EXPONENT,
        "maximum_gain": MAX_GAIN,
        "display_percentile": DISPLAY_PERCENTILE,
    },
    "coordinate_reference_system": "Unverified",
    "time_axis": "Nominal documentation-based",
    "processing_status": "Exploratory",
}


if not results.empty:

    total_samples = int(
        (
            results["trace_count"]
            * results["sample_count"]
        ).sum()
    )

    total_limit_samples = int(
        results["limit_samples"].sum()
    )

    summary.update({
        "total_traces": int(
            results["trace_count"].sum()
        ),
        "total_amplitude_samples": total_samples,
        "total_nominal_profile_length_m": float(
            results["nominal_length_m"].sum()
        ),
        "total_limit_samples": total_limit_samples,
        "total_limit_samples_pct": (
            100 * total_limit_samples / total_samples
        ),
        "profiles_with_limit_samples": int(
            (results["limit_samples"] > 0).sum()
        ),
    })


(REPORTS / "gpr_processing_report.json").write_text(
    json.dumps(summary, indent=4),
    encoding="utf-8",
)


print("\nGPR PROCESSING SUMMARY")
print("=" * 75)
print(json.dumps(summary, indent=4))

print("\nGPR SIGNAL PROCESSING COMPLETED")
print(f"Figures: {FIGURES}")
print(f"Processed data: {PROCESSED}")