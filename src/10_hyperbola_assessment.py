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
    map_coordinates,
)


ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw"
TABLES = ROOT / "outputs" / "tables"
REPORTS = ROOT / "outputs" / "reports"
FIGURES = ROOT / "outputs" / "figures" / "hyperbola"

for folder in [TABLES, REPORTS, FIGURES]:
    folder.mkdir(parents=True, exist_ok=True)


DX = 0.02
C = 0.299792458

HALF_WINDOW_M = 0.60
APEX_SEARCH_M = 0.16
APEX_SEARCH_NS = 1.50

VELOCITIES = np.linspace(
    0.06,
    0.15,
    19,
)

EPSILON_SCENARIOS = [
    6.0,
    9.0,
    12.0,
    16.0,
]

TIME_ZERO_SCENARIOS = [
    0.0,
    1.0,
    2.0,
]

MIN_CURVE_SCORE = 2.0
MIN_MODEL_ADVANTAGE = 0.5
MIN_WING_SUPPORT = 0.50


def preprocess(raw):

    signal = raw.astype(np.float64)

    signal -= signal.mean(
        axis=1,
        keepdims=True,
    )

    signal -= uniform_filter1d(
        signal,
        size=21,
        axis=1,
        mode="reflect",
    )

    signal -= signal.mean(
        axis=0,
        keepdims=True,
    )

    return signal


def build_score(signal):

    envelope = np.abs(
        hilbert(signal, axis=1)
    )

    envelope = gaussian_filter(
        envelope,
        sigma=(2.0, 2.0),
    )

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

    return np.clip(
        score,
        -5.0,
        15.0,
    )


def hyperbola_time(x, x0, t0, velocity):

    return np.sqrt(
        t0**2
        + 4.0 * (x - x0)**2
        / velocity**2
    )


def sample_curve(
    score,
    trace_indices,
    times,
    dt,
):

    coordinates = np.vstack([
        trace_indices,
        times / dt,
    ])

    return map_coordinates(
        score,
        coordinates,
        order=1,
        mode="constant",
        cval=np.nan,
        prefilter=False,
    )


def assess_candidate(
    score,
    trace_index,
    sample_index,
    dt,
):

    n_traces, n_samples = score.shape

    half_window = int(
        round(HALF_WINDOW_M / DX)
    )

    center = int(trace_index)

    start = center - half_window
    stop = center + half_window + 1

    if start < 0 or stop > n_traces:

        return {
            "assessment_status":
                "Insufficient spatial coverage",
            "hyperbola_supported": False,
        }

    indices = np.arange(
        start,
        stop,
    )

    x = indices * DX

    candidate_x = center * DX

    candidate_t = (
        sample_index * dt
    )

    x_options = (
        candidate_x
        + np.linspace(
            -APEX_SEARCH_M,
            APEX_SEARCH_M,
            9,
        )
    )

    t_options = (
        candidate_t
        + np.linspace(
            -APEX_SEARCH_NS,
            APEX_SEARCH_NS,
            13,
        )
    )

    t_options = t_options[
        t_options >= dt
    ]

    if not len(t_options):

        return {
            "assessment_status":
                "Invalid time search window",
            "hyperbola_supported": False,
        }

    best = None

    # Compare with a horizontal reflector.

    flat_scores = []

    for t0 in t_options:

        values = sample_curve(
            score,
            indices,
            np.full(
                len(indices),
                t0,
            ),
            dt,
        )

        if np.isfinite(values).all():

            flat_scores.append(
                float(values.mean())
            )

    if not flat_scores:

        return {
            "assessment_status":
                "Invalid horizontal reference",
            "hyperbola_supported": False,
        }

    best_flat = max(flat_scores)

    # Grid search for the best hyperbola.

    for x0 in x_options:

        left = x < x0 - 0.10
        right = x > x0 + 0.10

        if left.sum() < 10:
            continue

        if right.sum() < 10:
            continue

        for t0 in t_options:

            for velocity in VELOCITIES:

                times = hyperbola_time(
                    x,
                    x0,
                    t0,
                    velocity,
                )

                if times.max() > (
                    n_samples - 1
                ) * dt:
                    continue

                values = sample_curve(
                    score,
                    indices,
                    times,
                    dt,
                )

                if not np.isfinite(
                    values
                ).all():
                    continue

                mean_score = float(
                    values.mean()
                )

                left_support = float(
                    np.mean(
                        values[left] >= 1.0
                    )
                )

                right_support = float(
                    np.mean(
                        values[right] >= 1.0
                    )
                )

                wing_support = min(
                    left_support,
                    right_support,
                )

                objective = (
                    mean_score
                    * wing_support
                )

                if (
                    best is None
                    or objective
                    > best["objective"]
                ):

                    best = {
                        "apex_distance_m":
                            float(x0),
                        "apex_time_ns":
                            float(t0),
                        "fitted_velocity_m_ns":
                            float(velocity),
                        "curve_mean_score":
                            mean_score,
                        "left_wing_support":
                            left_support,
                        "right_wing_support":
                            right_support,
                        "minimum_wing_support":
                            wing_support,
                        "objective":
                            float(objective),
                    }

    if best is None:

        return {
            "assessment_status":
                "No admissible hyperbola",
            "hyperbola_supported": False,
        }

    advantage = (
        best["curve_mean_score"]
        - best_flat
    )

    velocity = best[
        "fitted_velocity_m_ns"
    ]

    velocity_at_boundary = bool(
        np.isclose(
            velocity,
            VELOCITIES.min(),
        )
        or np.isclose(
            velocity,
            VELOCITIES.max(),
        )
    )

    supported = bool(
        best["curve_mean_score"]
        >= MIN_CURVE_SCORE
        and advantage
        >= MIN_MODEL_ADVANTAGE
        and best["minimum_wing_support"]
        >= MIN_WING_SUPPORT
        and not velocity_at_boundary
    )

    t0 = best["apex_time_ns"]

    best.update({
        "horizontal_model_score":
            float(best_flat),

        "hyperbola_model_advantage":
            float(advantage),

        "velocity_at_search_boundary":
            velocity_at_boundary,

        "fitted_apparent_permittivity":
            float((C / velocity)**2),

        "fitted_apparent_depth_m":
            float(velocity * t0 / 2.0),

        "reference_depth_eps9_m":
            float(C / 3.0 * t0 / 2.0),

        "hyperbola_supported":
            supported,

        "assessment_status": (
            "Exploratory hyperbola support"
            if supported
            else "Insufficient hyperbola support"
        ),
    })

    return best

if __name__ == "__main__":
    candidates = pd.read_csv(
        TABLES / "reflection_candidates.csv",
        dtype={
            "location_id": str,
            "profile_id": str,
        },
    )

    metadata = pd.read_csv(
        TABLES / "standardized_profile_metadata.csv",
        dtype={
            "location_id": str,
            "profile_id": str,
        },
    ).set_index([
        "location_id",
        "profile_id",
    ])


    if candidates["candidate_id"].duplicated().any():

        raise ValueError(
            "Duplicate candidate identifiers."
        )


    files = {}

    for path in RAW.rglob("*"):

        if path.suffix.lower() in {
            ".sgy",
            ".segy",
        }:

            key = (
                path.parent.parent.name,
                path.stem,
            )

            if key in files:
                raise ValueError(
                    f"Duplicate SEG-Y profile: {key}"
                )

            files[key] = path


    results = []
    sensitivity = []

    print("\nHYPERBOLA ASSESSMENT")
    print("=" * 75)


    for (location, profile), group in candidates.groupby(
        ["location_id", "profile_id"],
        sort=True,
    ):

        prefix = f"{location}_{profile}"

        print(f"\nPROFILE: {prefix}")

        path = files[
            (location, profile)
        ]

        meta = metadata.loc[
            (location, profile)
        ]

        dt = float(
            meta["sample_interval_ns"]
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
                    "Unexpected sample format."
                )

            raw = np.asarray(
                f.trace.raw[:],
                dtype=np.float64,
            )

        if raw.shape != (
            int(meta["trace_count"]),
            int(meta["samples_per_trace"]),
        ):

            raise ValueError(
                f"Shape mismatch: {prefix}"
            )

        if not np.isfinite(raw).all():

            raise ValueError(
                f"Nonfinite signal: {prefix}"
            )

        signal = preprocess(raw)
        score = build_score(signal)

        profile_results = []

        for _, candidate in group.iterrows():

            result = assess_candidate(
                score,
                int(candidate["trace_index"]),
                int(candidate["sample_index"]),
                dt,
            )

            record = {
                **candidate.to_dict(),
                **result,
                "straight_track_verified": False,
                "time_zero_corrected": False,
                "ground_truth_verified": False,
                "absolute_crs_verified": False,
            }

            results.append(record)
            profile_results.append(record)

            if "apex_time_ns" in result:

                for epsilon in EPSILON_SCENARIOS:

                    velocity = (
                        C / np.sqrt(epsilon)
                    )

                    for offset in TIME_ZERO_SCENARIOS:

                        corrected_time = (
                            result["apex_time_ns"]
                            - offset
                        )

                        depth = (
                            velocity
                            * corrected_time
                            / 2.0
                            if corrected_time >= 0
                            else np.nan
                        )

                        sensitivity.append({
                            "candidate_id":
                                candidate["candidate_id"],

                            "location_id": location,
                            "profile_id": profile,

                            "relative_permittivity":
                                epsilon,

                            "assumed_time_zero_ns":
                                offset,

                            "scenario_velocity_m_ns":
                                velocity,

                            "scenario_depth_m":
                                depth,

                            "hyperbola_supported":
                                result["hyperbola_supported"],
                        })

            print(
                candidate["candidate_id"],
                "|",
                result["assessment_status"],
            )

        supported_records = [
            r for r in profile_results
            if r["hyperbola_supported"]
        ]

        print(
            f"Candidates: {len(group)} | "
            f"Supported: {len(supported_records)}"
        )

        # Radargram with fitted curves.

        n_traces, n_samples = signal.shape

        limit = max(
            float(np.percentile(
                np.abs(signal),
                98,
            )),
            1e-9,
        )

        extent = [
            -DX / 2,
            (n_traces - 0.5) * DX,
            (n_samples - 0.5) * dt,
            -dt / 2,
        ]

        fig, ax = plt.subplots(
            figsize=(15, 6),
        )

        ax.imshow(
            signal.T,
            cmap="gray",
            aspect="auto",
            extent=extent,
            vmin=-limit,
            vmax=limit,
        )

        for record in profile_results:

            ax.scatter(
                record["nominal_distance_m"],
                record["record_time_ns"],
                facecolors="none",
                edgecolors="orange",
                s=30,
                linewidths=0.8,
            )

        for record in supported_records:

            x0 = record["apex_distance_m"]
            t0 = record["apex_time_ns"]
            velocity = record[
                "fitted_velocity_m_ns"
            ]

            center_x = record[
                "nominal_distance_m"
            ]

            x = np.linspace(
                center_x - HALF_WINDOW_M,
                center_x + HALF_WINDOW_M,
                121,
            )

            times = hyperbola_time(
                x,
                x0,
                t0,
                velocity,
            )

            ax.plot(
                x,
                times,
                color="cyan",
                linewidth=1.3,
            )

            ax.scatter(
                x0,
                t0,
                color="cyan",
                marker="+",
                s=50,
            )

        ax.set_xlim(
            0,
            (n_traces - 1) * DX,
        )

        ax.set_ylim(
            (n_samples - 1) * dt,
            0,
        )

        ax.set_xlabel(
            "Nominal along-track distance (m)"
        )

        ax.set_ylabel(
            "Record time (ns)"
        )

        ax.set_title(
            f"{prefix} | "
            f"{len(group)} candidates | "
            f"{len(supported_records)} supported\n"
            "Exploratory physical-model assessment"
        )

        fig.tight_layout()

        fig.savefig(
            FIGURES
            / f"{prefix}_hyperbola.png",
            dpi=180,
            bbox_inches="tight",
        )

        plt.close(fig)


    result_df = pd.DataFrame(results)

    if len(result_df) != len(candidates):

        raise RuntimeError(
            "Candidate count mismatch."
        )


    result_df.to_csv(
        TABLES / "hyperbola_assessment.csv",
        index=False,
    )


    sensitivity_df = pd.DataFrame(
        sensitivity
    )

    sensitivity_df.to_csv(
        TABLES / "depth_sensitivity.csv",
        index=False,
    )


    status_counts = {
        str(key): int(value)
        for key, value in result_df[
            "assessment_status"
        ].value_counts().items()
    }


    supported = result_df[
        result_df["hyperbola_supported"]
    ]


    summary = {
        "input_candidates":
            len(candidates),

        "assessed_candidates":
            len(result_df),

        "hyperbola_supported_candidates":
            len(supported),

        "support_percentage":
            100.0 * len(supported)
            / max(len(result_df), 1),

        "assessment_status_counts":
            status_counts,

        "depth_sensitivity_records":
            len(sensitivity_df),

        "confirmed_utilities": 0,

        "ground_truth_validated": False,

        "synthetic_benchmark_completed": False,

        "absolute_crs_verified": False,

        "straight_track_verified": False,

        "time_zero_corrected": False,

        "parameters": {
            "half_window_m":
                HALF_WINDOW_M,

            "apex_search_m":
                APEX_SEARCH_M,

            "apex_search_ns":
                APEX_SEARCH_NS,

            "velocity_min_m_ns":
                float(VELOCITIES.min()),

            "velocity_max_m_ns":
                float(VELOCITIES.max()),

            "minimum_curve_score":
                MIN_CURVE_SCORE,

            "minimum_model_advantage":
                MIN_MODEL_ADVANTAGE,

            "minimum_wing_support":
                MIN_WING_SUPPORT,

            "epsilon_scenarios":
                EPSILON_SCENARIOS,

            "time_zero_scenarios_ns":
                TIME_ZERO_SCENARIOS,
        },
    }


    (REPORTS / "hyperbola_assessment_summary.json").write_text(
        json.dumps(
            summary,
            indent=4,
            allow_nan=False,
        ),
        encoding="utf-8",
    )


    print("\nHYPERBOLA ASSESSMENT SUMMARY")
    print("=" * 75)

    print(json.dumps(
        summary,
        indent=4,
    ))

    print("\nHYPERBOLA ASSESSMENT COMPLETED")
    print(f"Figures: {FIGURES}")