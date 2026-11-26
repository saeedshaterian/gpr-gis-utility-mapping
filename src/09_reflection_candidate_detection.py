from pathlib import Path
import json

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import segyio

from scipy.signal import hilbert
from scipy.ndimage import (
    uniform_filter1d,
    gaussian_filter,
    maximum_filter,
)


ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw"
TABLES = ROOT / "outputs" / "tables"
REPORTS = ROOT / "outputs" / "reports"
FIGURES = ROOT / "outputs" / "figures" / "detection"

for folder in [TABLES, REPORTS, FIGURES]:
    folder.mkdir(parents=True, exist_ok=True)


DX_M = 0.02
C_M_NS = 0.299792458

DEWOW_SAMPLES = 21

MIN_TIME_NS = 3.0
MAX_TIME_NS = 35.0

MIN_DISTANCE_M = 0.30
MIN_TIME_SEPARATION_NS = 2.0

ROBUST_THRESHOLD = 5.0

MAX_CANDIDATES_PER_PROFILE = 100


metadata = pd.read_csv(
    TABLES / "standardized_profile_metadata.csv",
    dtype={
        "location_id": str,
        "profile_id": str,
    },
)

if metadata.duplicated(
    ["location_id", "profile_id"]
).any():
    raise ValueError("Duplicate profile metadata.")

metadata = metadata.set_index(
    ["location_id", "profile_id"]
)


def preprocess_signal(raw):

    signal = raw.astype(np.float64)

    # Trace-wise DC removal.
    signal -= signal.mean(
        axis=1,
        keepdims=True,
    )

    # Dewow filter along the time axis.
    signal -= uniform_filter1d(
        signal,
        size=DEWOW_SAMPLES,
        axis=1,
        mode="reflect",
    )

    # Remove the mean background trace.
    signal -= signal.mean(
        axis=0,
        keepdims=True,
    )

    return signal


def detect_candidates(signal, dt_ns):

    envelope = np.abs(
        hilbert(signal, axis=1)
    )

    envelope = gaussian_filter(
        envelope,
        sigma=(2.0, 2.0),
    )

    time_ns = (
        np.arange(signal.shape[1]) * dt_ns
    )

    valid_time = (
        (time_ns >= MIN_TIME_NS)
        & (time_ns <= MAX_TIME_NS)
    )

    # Normalize separately at each time sample.
    # This reduces sensitivity to depth-dependent
    # amplitude attenuation.

    median = np.median(
        envelope,
        axis=0,
        keepdims=True,
    )

    mad = np.median(
        np.abs(envelope - median),
        axis=0,
        keepdims=True,
    )

    floor = max(
        float(np.median(envelope)) * 0.01,
        1e-9,
    )

    scale = np.maximum(
        1.4826 * mad,
        floor,
    )

    score = (
        envelope - median
    ) / scale

    trace_radius = max(
        1,
        int(np.ceil(
            MIN_DISTANCE_M / DX_M
        )),
    )

    time_radius = max(
        1,
        int(np.ceil(
            MIN_TIME_SEPARATION_NS / dt_ns
        )),
    )

    local_max = maximum_filter(
        score,
        size=(
            2 * trace_radius + 1,
            2 * time_radius + 1,
        ),
        mode="nearest",
    )

    mask = (
        (score == local_max)
        & (score >= ROBUST_THRESHOLD)
        & valid_time[None, :]
    )

    # Avoid Hilbert and filter boundary artifacts.
    edge = 5

    mask[:edge, :] = False
    mask[-edge:, :] = False

    indices = np.argwhere(mask)

    ranked = sorted(
        indices,
        key=lambda ij: score[
            ij[0], ij[1]
        ],
        reverse=True,
    )

    selected = []

    for trace_index, sample_index in ranked:

        trace_index = int(trace_index)
        sample_index = int(sample_index)

        too_close = any(
            abs(trace_index - old_i)
            <= trace_radius
            and
            abs(sample_index - old_j)
            <= time_radius
            for old_i, old_j in selected
        )

        if too_close:
            continue

        selected.append(
            (trace_index, sample_index)
        )

        if len(selected) >= MAX_CANDIDATES_PER_PROFILE:
            break

    return envelope, score, selected


files = sorted(
    p for p in RAW.rglob("*")
    if p.is_file()
    and p.suffix.lower() in {
        ".sgy", ".segy"
    }
)

if not files:
    raise RuntimeError("No SEG-Y files found.")


all_candidates = []
profile_records = []
errors = []

print("\nGPR REFLECTION CANDIDATE DETECTION")
print("=" * 75)


for index, path in enumerate(files, start=1):

    location = path.parent.parent.name
    profile = path.stem
    prefix = f"{location}_{profile}"

    print(f"\n[{index}/{len(files)}] {prefix}")

    try:

        meta = metadata.loc[
            (location, profile)
        ]

        dt_ns = float(
            meta["sample_interval_ns"]
        )

        epsilon = float(
            meta["relative_permittivity"]
        )

        if dt_ns <= 0 or epsilon <= 0:
            raise ValueError(
                "Invalid physical metadata."
            )

        velocity = (
            C_M_NS / np.sqrt(epsilon)
        )

        with segyio.open(
            str(path),
            mode="r",
            ignore_geometry=True,
            strict=False,
            endian="little",
        ) as f:

            if int(
                f.bin[segyio.BinField.Format]
            ) != 3:
                raise ValueError(
                    "Unexpected SEG-Y sample format."
                )

            raw = np.asarray(
                f.trace.raw[:],
                dtype=np.float64,
            )

        if raw.ndim != 2:
            raise ValueError(
                "Unexpected signal dimensions."
            )

        if raw.shape != (
            int(meta["trace_count"]),
            int(meta["samples_per_trace"]),
        ):
            raise ValueError(
                "Signal/metadata shape mismatch."
            )

        if not np.isfinite(raw).all():
            raise ValueError(
                "Nonfinite signal samples."
            )

        signal = preprocess_signal(raw)

        envelope, score, selected = (
            detect_candidates(
                signal,
                dt_ns,
            )
        )

        candidates = []

        for rank, (i, j) in enumerate(
            selected,
            start=1,
        ):

            time_ns = j * dt_ns

            depth_m = (
                velocity * time_ns / 2.0
            )

            candidates.append({
                "candidate_id": (
                    f"{prefix}_C{rank:03d}"
                ),
                "location_id": location,
                "profile_id": profile,
                "trace_index": i,
                "sample_index": j,
                "nominal_distance_m": i * DX_M,
                "record_time_ns": time_ns,
                "relative_permittivity": epsilon,
                "velocity_m_ns": velocity,
                "theoretical_depth_m": depth_m,
                "processed_amplitude": float(
                    signal[i, j]
                ),
                "envelope_amplitude": float(
                    envelope[i, j]
                ),
                "robust_amplitude_score": float(
                    score[i, j]
                ),
                "time_zero_corrected": False,
                "absolute_crs_verified": False,
                "hyperbola_validated": False,
                "ground_truth_verified": False,
                "candidate_status": (
                    "Unverified reflection candidate"
                ),
            })

        n_traces, n_samples = raw.shape

        extent = [
            -DX_M / 2,
            (n_traces - 0.5) * DX_M,
            (n_samples - 0.5) * dt_ns,
            -dt_ns / 2,
        ]

        limit = max(
            float(np.percentile(
                np.abs(signal), 98
            )),
            1e-9,
        )

        fig, axes = plt.subplots(
            2,
            1,
            figsize=(14, 9),
            sharex=True,
        )

        axes[0].imshow(
            signal.T,
            cmap="gray",
            aspect="auto",
            extent=extent,
            vmin=-limit,
            vmax=limit,
        )

        axes[0].set_title(
            "Preprocessed radargram"
        )

        image = axes[1].imshow(
            score.T,
            cmap="viridis",
            aspect="auto",
            extent=extent,
            vmin=0,
            vmax=max(
                10,
                ROBUST_THRESHOLD,
            ),
        )

        for ax in axes:

            for candidate in candidates:

                ax.scatter(
                    candidate["nominal_distance_m"],
                    candidate["record_time_ns"],
                    facecolors="none",
                    edgecolors="red",
                    linewidths=0.8,
                    s=35,
                )

            ax.set_ylabel(
                "Record time (ns)"
            )

            ax.set_ylim(
                (n_samples - 0.5) * dt_ns,
                -dt_ns / 2,
            )

        axes[1].set_title(
            "Robust envelope score and "
            "unverified reflection candidates"
        )

        axes[1].set_xlabel(
            "Nominal along-track distance (m)"
        )

        fig.colorbar(
            image,
            ax=axes[1],
            label="Robust amplitude score",
        )

        fig.suptitle(
            f"{prefix} | "
            f"{len(candidates)} candidates"
        )

        fig.tight_layout()

        fig.savefig(
            FIGURES
            / f"{prefix}_candidates.png",
            dpi=180,
            bbox_inches="tight",
        )

        plt.close(fig)

        all_candidates.extend(candidates)

        profile_records.append({
            "location_id": location,
            "profile_id": profile,
            "trace_count": n_traces,
            "sample_count": n_samples,
            "candidate_count": len(candidates),
            "max_candidate_score": (
                max(
                    c["robust_amplitude_score"]
                    for c in candidates
                )
                if candidates else None
            ),
        })

        print(
            f"Traces: {n_traces} | "
            f"Samples: {n_samples}"
        )

        print(
            "Reflection candidates:",
            len(candidates),
        )

        print("Detection completed.")

    except Exception as exc:

        errors.append({
            "profile": prefix,
            "error_type": type(exc).__name__,
            "error": str(exc),
        })

        print(f"ERROR: {exc}")


candidate_columns = [
    "candidate_id",
    "location_id",
    "profile_id",
    "trace_index",
    "sample_index",
    "nominal_distance_m",
    "record_time_ns",
    "relative_permittivity",
    "velocity_m_ns",
    "theoretical_depth_m",
    "processed_amplitude",
    "envelope_amplitude",
    "robust_amplitude_score",
    "time_zero_corrected",
    "absolute_crs_verified",
    "hyperbola_validated",
    "ground_truth_verified",
    "candidate_status",
]

candidate_df = pd.DataFrame(
    all_candidates,
    columns=candidate_columns,
)

candidate_df.to_csv(
    TABLES / "reflection_candidates.csv",
    index=False,
)

pd.DataFrame(profile_records).to_csv(
    TABLES / "reflection_profile_summary.csv",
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
    TABLES / "reflection_detection_errors.csv",
    index=False,
)


summary = {
    "discovered_profiles": len(files),
    "processed_profiles": len(profile_records),
    "failed_profiles": len(errors),
    "total_candidates": len(candidate_df),
    "profiles_with_candidates": sum(
        r["candidate_count"] > 0
        for r in profile_records
    ),
    "confirmed_utilities": 0,
    "detection_parameters": {
        "minimum_time_ns": MIN_TIME_NS,
        "maximum_time_ns": MAX_TIME_NS,
        "minimum_distance_m": MIN_DISTANCE_M,
        "minimum_time_separation_ns": (
            MIN_TIME_SEPARATION_NS
        ),
        "robust_threshold": ROBUST_THRESHOLD,
        "dewow_window_samples": DEWOW_SAMPLES,
        "maximum_candidates_per_profile": (
            MAX_CANDIDATES_PER_PROFILE
        ),
    },
    "ground_truth_validated": False,
    "hyperbola_validated": False,
    "absolute_crs_verified": False,
    "time_zero_corrected": False,
    "status": "Exploratory candidate detection",
}

(REPORTS / "reflection_detection_summary.json").write_text(
    json.dumps(
        summary,
        indent=4,
        allow_nan=False,
    ),
    encoding="utf-8",
)

print("\nREFLECTION DETECTION SUMMARY")
print("=" * 75)

print(json.dumps(summary, indent=4))

print("\nREFLECTION DETECTION COMPLETED")
print(f"Figures: {FIGURES}")