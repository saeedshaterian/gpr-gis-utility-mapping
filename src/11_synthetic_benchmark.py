from pathlib import Path
import importlib
import json

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]

TABLES = ROOT / "outputs" / "tables"
REPORTS = ROOT / "outputs" / "reports"
FIGURES = ROOT / "outputs" / "figures" / "benchmark"

for folder in [TABLES, REPORTS, FIGURES]:
    folder.mkdir(parents=True, exist_ok=True)


# Reuse the real-data assessment algorithm.

model = importlib.import_module(
    "10_hyperbola_assessment"
)

preprocess = model.preprocess
build_score = model.build_score
assess_candidate = model.assess_candidate


DX = 0.02
DT = 0.098
C = 0.299792458

N_TRACES = 201
N_SAMPLES = 512

FREQUENCY_GHZ = 0.5

X = np.arange(N_TRACES) * DX
T = np.arange(N_SAMPLES) * DT

TARGET_X = 2.0

DEPTHS = [
    0.25,
    0.50,
    0.75,
    1.00,
]

PERMITTIVITIES = [
    6.0,
    9.0,
    12.0,
    16.0,
]

NOISE_LEVELS = [
    0.02,
    0.10,
    0.25,
]

SEEDS = [
    42,
    43,
    44,
]


def ricker(time, frequency):

    a = (
        np.pi
        * frequency
        * time
    )**2

    return (
        1.0 - 2.0 * a
    ) * np.exp(-a)


def make_radargram(
    scenario,
    depth,
    epsilon,
    noise,
    seed,
):

    rng = np.random.default_rng(seed)

    velocity = C / np.sqrt(epsilon)

    apex_time = (
        2.0 * depth / velocity
    )

    travel_time = (
        2.0
        * np.sqrt(
            depth**2
            + (X - TARGET_X)**2
        )
        / velocity
    )

    signal = rng.normal(
        0.0,
        noise,
        size=(N_TRACES, N_SAMPLES),
    )

    if scenario in {
        "hyperbola",
        "mixed",
    }:

        attenuation = (
            depth
            / np.sqrt(
                depth**2
                + (X - TARGET_X)**2
            )
        )

        reflection = ricker(
            T[None, :]
            - travel_time[:, None],
            FREQUENCY_GHZ,
        )

        signal += (
            attenuation[:, None]
            * reflection
        )

    if scenario in {
        "horizontal",
        "mixed",
    }:

        flat_time = (
            apex_time
            if scenario == "horizontal"
            else 4.0
        )

        # Spatially varying amplitude prevents
        # complete removal by background subtraction.

        amplitude = (
            0.6
            + 0.2 * np.sin(
                2.0 * np.pi * X / 2.5
            )
        )

        horizontal = ricker(
            T - flat_time,
            FREQUENCY_GHZ,
        )

        signal += (
            amplitude[:, None]
            * horizontal[None, :]
        )

    return signal, velocity, apex_time


def save_figure(
    signal,
    result,
    scenario,
    case_id,
    depth,
    velocity,
    apex_time,
):

    limit = max(
        np.percentile(
            np.abs(signal),
            98,
        ),
        1e-9,
    )

    fig, ax = plt.subplots(
        figsize=(10, 6)
    )

    ax.imshow(
        signal.T,
        cmap="gray",
        aspect="auto",
        extent=[
            -DX / 2,
            X[-1] + DX / 2,
            T[-1] + DT / 2,
            -DT / 2,
        ],
        vmin=-limit,
        vmax=limit,
    )

    if scenario in {
        "hyperbola",
        "mixed",
    }:

        truth_time = (
            2.0
            * np.sqrt(
                depth**2
                + (X - TARGET_X)**2
            )
            / velocity
        )

        ax.plot(
            X,
            truth_time,
            color="lime",
            linestyle="--",
            linewidth=1.2,
            label="Known synthetic response",
        )

    ax.scatter(
        TARGET_X,
        apex_time,
        facecolors="none",
        edgecolors="orange",
        s=60,
        label="Supplied candidate",
    )

    if result.get(
        "hyperbola_supported",
        False,
    ):

        x0 = result[
            "apex_distance_m"
        ]

        t0 = result[
            "apex_time_ns"
        ]

        fitted_v = result[
            "fitted_velocity_m_ns"
        ]

        local_x = np.linspace(
            TARGET_X - model.HALF_WINDOW_M,
            TARGET_X + model.HALF_WINDOW_M,
            121,
        )

        fitted_time = (
            model.hyperbola_time(
                local_x,
                x0,
                t0,
                fitted_v,
            )
        )

        ax.plot(
            local_x,
            fitted_time,
            color="cyan",
            linewidth=1.5,
            label="Fitted hyperbola",
        )

    ax.set_xlim(0, X[-1])
    ax.set_ylim(T[-1], 0)

    ax.set_xlabel("Distance (m)")
    ax.set_ylabel("Two-way travel time (ns)")

    ax.set_title(
        f"{case_id} | {scenario}\n"
        f"{result['assessment_status']}"
    )

    ax.legend(
        loc="lower right"
    )

    fig.tight_layout()

    fig.savefig(
        FIGURES / f"{case_id}.png",
        dpi=180,
        bbox_inches="tight",
    )

    plt.close(fig)


records = []

case_number = 0

print("\nSYNTHETIC GPR BENCHMARK")
print("=" * 75)


for scenario in [
    "hyperbola",
    "mixed",
    "horizontal",
    "noise_only",
]:

    print(f"\nSCENARIO: {scenario}")

    for depth in DEPTHS:

        for epsilon in PERMITTIVITIES:

            for noise in NOISE_LEVELS:

                for seed in SEEDS:

                    case_number += 1

                    case_id = (
                        f"SYN_{case_number:04d}"
                    )

                    raw, velocity, apex_time = (
                        make_radargram(
                            scenario,
                            depth,
                            epsilon,
                            noise,
                            seed,
                        )
                    )

                    signal = preprocess(raw)

                    score = build_score(signal)

                    trace_index = int(
                        round(TARGET_X / DX)
                    )

                    sample_index = int(
                        round(apex_time / DT)
                    )

                    result = assess_candidate(
                        score,
                        trace_index,
                        sample_index,
                        DT,
                    )

                    target_present = (
                        scenario in {
                            "hyperbola",
                            "mixed",
                        }
                    )

                    supported = bool(
                        result.get(
                            "hyperbola_supported",
                            False,
                        )
                    )

                    record = {
                        "case_id": case_id,
                        "scenario": scenario,
                        "seed": seed,
                        "noise_std": noise,
                        "target_present":
                            target_present,
                        "true_depth_m":
                            depth
                            if target_present
                            else np.nan,
                        "true_velocity_m_ns":
                            velocity
                            if target_present
                            else np.nan,
                        "true_apex_x_m":
                            TARGET_X
                            if target_present
                            else np.nan,
                        "true_apex_time_ns":
                            apex_time
                            if target_present
                            else np.nan,
                        **result,
                    }

                    if (
                        target_present
                        and supported
                    ):

                        record.update({

                            "depth_error_m":
                                result[
                                    "fitted_apparent_depth_m"
                                ] - depth,

                            "velocity_error_m_ns":
                                result[
                                    "fitted_velocity_m_ns"
                                ] - velocity,

                            "apex_position_error_m":
                                result[
                                    "apex_distance_m"
                                ] - TARGET_X,

                            "apex_time_error_ns":
                                result[
                                    "apex_time_ns"
                                ] - apex_time,
                        })

                    records.append(record)

                    if (
                        epsilon == 9.0
                        and noise == 0.10
                        and seed == 42
                    ):

                        save_figure(
                            signal,
                            result,
                            scenario,
                            case_id,
                            depth,
                            velocity,
                            apex_time,
                        )

                    if case_number % 24 == 0:

                        print(
                            f"Completed "
                            f"{case_number} cases"
                        )


df = pd.DataFrame(records)

df.to_csv(
    TABLES / "synthetic_benchmark_results.csv",
    index=False,
)


truth = df[
    "target_present"
].astype(bool)

pred = df[
    "hyperbola_supported"
].astype(bool)


tp = int((truth & pred).sum())
tn = int((~truth & ~pred).sum())
fp = int((~truth & pred).sum())
fn = int((truth & ~pred).sum())


def safe_divide(a, b):

    return (
        float(a / b)
        if b > 0
        else None
    )


def error_metrics(column):

    if column not in df.columns:
        return None

    values = df[column].dropna()

    if values.empty:
        return None

    return {
        "count": int(len(values)),
        "mae": float(
            np.abs(values).mean()
        ),
        "rmse": float(
            np.sqrt(
                np.mean(values**2)
            )
        ),
        "bias": float(
            values.mean()
        ),
    }


group_summary = (
    df.groupby(
        ["scenario", "noise_std"]
    )
    .agg(
        cases=("case_id", "count"),
        supported=(
            "hyperbola_supported",
            "sum",
        ),
    )
    .reset_index()
)

group_summary[
    "support_rate_pct"
] = (
    100.0
    * group_summary["supported"]
    / group_summary["cases"]
)

group_summary.to_csv(
    TABLES / "synthetic_benchmark_by_scenario.csv",
    index=False,
)


summary = {

    "total_cases": int(len(df)),

    "positive_cases": int(truth.sum()),

    "negative_cases": int((~truth).sum()),

    "true_positive": tp,

    "true_negative": tn,

    "false_positive": fp,

    "false_negative": fn,

    "sensitivity": safe_divide(
        tp,
        tp + fn,
    ),

    "specificity": safe_divide(
        tn,
        tn + fp,
    ),

    "precision": safe_divide(
        tp,
        tp + fp,
    ),

    "accuracy": safe_divide(
        tp + tn,
        len(df),
    ),

    "false_positive_rate": safe_divide(
        fp,
        fp + tn,
    ),

    "depth_error_m": error_metrics(
        "depth_error_m"
    ),

    "velocity_error_m_ns": error_metrics(
        "velocity_error_m_ns"
    ),

    "apex_position_error_m": error_metrics(
        "apex_position_error_m"
    ),

    "apex_time_error_ns": error_metrics(
        "apex_time_error_ns"
    ),

    "benchmark_type":
        "Candidate-conditioned synthetic assessment",

    "forward_model":
        "Analytical point-diffractor response",

    "candidate_location_supplied": True,

    "end_to_end_detector_validated": False,

    "full_wave_simulation": False,

    "field_ground_truth_validated": False,

    "synthetic_benchmark_completed": True,
}


(REPORTS / "synthetic_benchmark_summary.json").write_text(
    json.dumps(
        summary,
        indent=4,
        allow_nan=False,
    ),
    encoding="utf-8",
)


fig, ax = plt.subplots(
    figsize=(9, 5)
)

for scenario, group in group_summary.groupby(
    "scenario"
):

    ax.plot(
        group["noise_std"],
        group["support_rate_pct"],
        marker="o",
        linewidth=1.5,
        label=scenario,
    )

ax.set_xlabel("Synthetic noise standard deviation")
ax.set_ylabel("Hyperbola support rate (%)")
ax.set_ylim(-5, 105)

ax.grid(alpha=0.3)
ax.legend()

ax.set_title(
    "Synthetic benchmark: noise sensitivity"
)

fig.tight_layout()

fig.savefig(
    FIGURES / "noise_sensitivity.png",
    dpi=200,
    bbox_inches="tight",
)

plt.close(fig)


print("\nBENCHMARK BY SCENARIO")
print("=" * 75)

print(
    group_summary.to_string(
        index=False
    )
)

print("\nSYNTHETIC BENCHMARK SUMMARY")
print("=" * 75)

print(
    json.dumps(
        summary,
        indent=4,
    )
)

print("\nSYNTHETIC BENCHMARK COMPLETED")
print(f"Figures: {FIGURES}")