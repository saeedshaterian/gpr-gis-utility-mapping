"""
Cross-Site GPR Quality Analysis
================================

Analysis version: 1.1.0
QA rule version: 1.0.0

Purpose
-------
Exploratory cross-site assessment of GPR data quality,
metadata consistency, spatial coordinate redundancy,
signal numerical limits, and fitness for engineering use.

The analysis preserves the hierarchical structure of
profiles, survey activities, and survey sites.

No confirmatory statistical inference or field utility
detection accuracy is claimed.
"""

from pathlib import Path
import argparse
import json
import platform
from importlib.metadata import version

import numpy as np
import pandas as pd
import scipy

from scipy.stats import spearmanr

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from adjustText import adjust_text


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

OUTPUT = ROOT / "outputs" / "cross_site"

TABLES = OUTPUT / "tables"
FIGURES = OUTPUT / "figures"
REPORTS = OUTPUT / "reports"

DEFAULT_SITES = {
    "07": ROOT,
    "04": ROOT.parent / "gpr-gis-site04-validation",
    "06": ROOT.parent / "gpr-gis-site06-validation",
}

KEYS = [
    "location_id",
    "profile_id",
]

STATUSES = [
    "PASS",
    "WARNING",
    "FAIL",
    "UNKNOWN",
]

ANALYSIS_VERSION = "1.1.0"

QA_RULE_VERSION = "1.0.0"

EXPECTED_RULE_COUNT = 28

REQUIRED_FILES = {
    "qa": "fieldwork_qa_profile_results.csv",
    "checks": "fieldwork_qa_all_checks.csv",
    "issues": "fieldwork_qa_issue_register.csv",
    "geometry": "gis_geometry_quality.csv",
    "processing": "gpr_processing_summary.csv",
    "metadata": "standardized_profile_metadata.csv",
}

METRICS = [
    "trace_count",
    "nominal_length_m",
    "unique_position_pct",
    "zero_step_pct",
    "nominal_to_native_ratio",
    "limit_samples_pct",
    "numerical_limits_per_million",
    "rms_amplitude",
]

PURPOSE_STATUS_COLUMNS = [
    "signal_analysis_status",
    "relative_mapping_status",
    "absolute_mapping_status",
    "quantitative_depth_status",
]


# ============================================================
# DATA LOADING
# ============================================================

def read_table(path, unique=False):

    if not path.is_file():
        raise FileNotFoundError(path)

    df = pd.read_csv(
        path,
        dtype={
            "location_id": str,
            "profile_id": str,
        },
    )

    missing = set(KEYS) - set(df.columns)

    if missing:
        raise ValueError(
            f"{path.name}: missing columns {missing}"
        )

    if df[KEYS].isna().any().any():
        raise ValueError(
            f"{path.name}: missing profile identifiers"
        )

    if unique and df.duplicated(KEYS).any():
        raise ValueError(
            f"{path.name}: duplicate profile identifiers"
        )

    return df


def profile_keys(df):

    return set(
        df[KEYS].itertuples(
            index=False,
            name=None,
        )
    )


def select_columns(df, columns):

    required = KEYS + columns

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing columns: {missing}"
        )

    return df[required].copy()


def safe_ratio(numerator, denominator, scale=1):

    if denominator == 0:
        return np.nan

    return scale * numerator / denominator


# ============================================================
# QA CONSISTENCY VALIDATION
# ============================================================

def validate_qa_checks(site, qa, checks, issues):

    if not checks["status"].isin(STATUSES).all():
        raise ValueError(
            f"Site {site}: invalid QA status"
        )

    if checks["rule_id"].isna().any():
        raise ValueError(
            f"Site {site}: missing QA rule identifier"
        )

    if checks.duplicated(
        KEYS + ["rule_id"]
    ).any():

        raise ValueError(
            f"Site {site}: duplicate QA rule executions"
        )

    versions = checks[
        "rule_version"
    ].astype(str).unique()

    if (
        len(versions) != 1
        or versions[0] != QA_RULE_VERSION
    ):

        raise ValueError(
            f"Site {site}: unexpected QA rule version"
        )

    rule_sets = checks.groupby(
        KEYS
    )["rule_id"].agg(
        lambda values: frozenset(values)
    )

    if len(set(rule_sets)) != 1:

        raise ValueError(
            f"Site {site}: inconsistent rule sets"
        )

    rule_counts = checks.groupby(KEYS).size()

    if not rule_counts.eq(
        EXPECTED_RULE_COUNT
    ).all():

        raise ValueError(
            f"Site {site}: unexpected number of rules"
        )

    expected_issues = checks.loc[
        checks["status"] != "PASS",
        KEYS + ["rule_id", "status"],
    ]

    issue_columns = KEYS + [
        "rule_id",
        "status",
    ]

    if issues.duplicated(
        KEYS + ["rule_id"]
    ).any():

        raise ValueError(
            f"Site {site}: duplicate issue records"
        )

    expected_issue_set = set(
        expected_issues.itertuples(
            index=False,
            name=None,
        )
    )

    observed_issue_set = set(
        issues[issue_columns].itertuples(
            index=False,
            name=None,
        )
    )

    if expected_issue_set != observed_issue_set:

        raise ValueError(
            f"Site {site}: issue register mismatch"
        )

    observed_counts = (
        checks.groupby(
            KEYS + ["status"]
        )
        .size()
        .unstack(fill_value=0)
        .reindex(
            columns=STATUSES,
            fill_value=0,
        )
        .reset_index()
    )

    comparison = qa.merge(
        observed_counts,
        on=KEYS,
        how="left",
        validate="one_to_one",
    )

    mappings = {
        "warning_count": "WARNING",
        "failure_count": "FAIL",
        "unknown_count": "UNKNOWN",
    }

    for reported, calculated in mappings.items():

        if not comparison[reported].eq(
            comparison[calculated]
        ).all():

            raise ValueError(
                f"Site {site}: inconsistent {reported}"
            )

    for column in PURPOSE_STATUS_COLUMNS:

        if not qa[column].isin(STATUSES).all():

            raise ValueError(
                f"Site {site}: invalid {column}"
            )


# ============================================================
# SITE DATA INTEGRATION
# ============================================================

def load_site(site, root):

    directory = root / "outputs" / "tables"

    tables = {}

    for name, filename in REQUIRED_FILES.items():

        tables[name] = read_table(
            directory / filename,
            unique=name not in {
                "checks",
                "issues",
            },
        )

    qa = tables["qa"].copy()

    checks = tables["checks"].copy()

    issues = tables["issues"].copy()

    expected_keys = profile_keys(qa)

    if not expected_keys:

        raise ValueError(
            f"Site {site}: no profiles"
        )

    for name in [
        "geometry",
        "processing",
        "metadata",
        "checks",
    ]:

        if profile_keys(
            tables[name]
        ) != expected_keys:

            raise ValueError(
                f"Site {site}: inconsistent keys in {name}"
            )

    if not qa[
        "location_id"
    ].str.startswith(site + ".").all():

        raise ValueError(
            f"Site {site}: unexpected activity identifiers"
        )

    validate_qa_checks(
        site,
        qa,
        checks,
        issues,
    )

    geometry = select_columns(
        tables["geometry"],
        [
            "trace_count",
            "unique_positions",
            "zero_step_count",
            "zero_step_pct",
            "nominal_length_m",
            "native_length",
            "nominal_to_native_ratio",
        ],
    ).rename(columns={
        "trace_count": "geometry_trace_count",
    })

    processing = select_columns(
        tables["processing"],
        [
            "trace_count",
            "sample_count",
            "limit_samples",
            "limit_samples_pct",
            "rms_amplitude",
        ],
    ).rename(columns={
        "trace_count": "processing_trace_count",
        "limit_samples": "processing_limit_samples",
        "limit_samples_pct": "processing_limit_samples_pct",
    })

    metadata = select_columns(
        tables["metadata"],
        [
            "trace_count",
            "samples_per_trace",
            "sample_interval_ns",
            "relative_permittivity",
        ],
    ).rename(columns={
        "trace_count": "metadata_trace_count",
    })

    profiles = select_columns(
        qa,
        [
            "trace_count",
            "warning_count",
            "failure_count",
            "unknown_count",
            "limit_samples",
            "limit_samples_pct",
        ] + PURPOSE_STATUS_COLUMNS,
    )

    for table in [
        geometry,
        processing,
        metadata,
    ]:

        profiles = profiles.merge(
            table,
            on=KEYS,
            how="inner",
            validate="one_to_one",
        )

    if len(profiles) != len(qa):

        raise ValueError(
            f"Site {site}: incomplete profile integration"
        )

    for column in [
        "geometry_trace_count",
        "processing_trace_count",
        "metadata_trace_count",
    ]:

        if not profiles[column].eq(
            profiles["trace_count"]
        ).all():

            raise ValueError(
                f"Site {site}: trace count mismatch"
            )

    if not profiles["sample_count"].eq(
        profiles["samples_per_trace"]
    ).all():

        raise ValueError(
            f"Site {site}: sample count mismatch"
        )

    if not profiles["limit_samples"].eq(
        profiles["processing_limit_samples"]
    ).all():

        raise ValueError(
            f"Site {site}: numerical limit count mismatch"
        )

    required_numeric = [
        "trace_count",
        "samples_per_trace",
        "unique_positions",
        "zero_step_count",
        "limit_samples",
        "nominal_length_m",
    ]

    for column in required_numeric:

        profiles[column] = pd.to_numeric(
            profiles[column],
            errors="raise",
        )

        if not np.isfinite(
            profiles[column]
        ).all():

            raise ValueError(
                f"Site {site}: nonfinite {column}"
            )

    count_columns = [
        "trace_count",
        "samples_per_trace",
        "unique_positions",
        "zero_step_count",
        "limit_samples",
    ]

    for column in count_columns:

        values = profiles[column]

        if not np.equal(
            values,
            np.floor(values),
        ).all():

            raise ValueError(
                f"Site {site}: noninteger {column}"
            )

    profiles["amplitude_samples"] = (
        profiles["trace_count"]
        * profiles["samples_per_trace"]
    )

    profiles["coordinate_transitions"] = (
        profiles["trace_count"] - 1
    )

    invalid_counts = (
        (profiles["trace_count"] < 1)
        | (profiles["samples_per_trace"] < 1)
        | (profiles["unique_positions"] < 1)
        | (
            profiles["unique_positions"]
            > profiles["trace_count"]
        )
        | (profiles["zero_step_count"] < 0)
        | (
            profiles["zero_step_count"]
            > profiles["coordinate_transitions"]
        )
        | (profiles["limit_samples"] < 0)
        | (
            profiles["limit_samples"]
            > profiles["amplitude_samples"]
        )
        | (profiles["nominal_length_m"] < 0)
    )

    if invalid_counts.any():

        raise ValueError(
            f"Site {site}: invalid numerical counts"
        )

    profiles["unique_position_pct"] = (
        100
        * profiles["unique_positions"]
        / profiles["trace_count"]
    )

    profiles["numerical_limits_per_million"] = (
        1_000_000
        * profiles["limit_samples"]
        / profiles["amplitude_samples"]
    )

    expected_limit_pct = (
        100
        * profiles["limit_samples"]
        / profiles["amplitude_samples"]
    )

    for column in [
        "limit_samples_pct",
        "processing_limit_samples_pct",
    ]:

        if not np.allclose(
            profiles[column],
            expected_limit_pct,
            rtol=1e-6,
            atol=1e-8,
        ):

            raise ValueError(
                f"Site {site}: inconsistent {column}"
            )

    valid_transitions = (
        profiles["coordinate_transitions"] > 0
    )

    expected_zero_pct = (
        100
        * profiles.loc[
            valid_transitions,
            "zero_step_count",
        ]
        / profiles.loc[
            valid_transitions,
            "coordinate_transitions",
        ]
    )

    if not np.allclose(
        profiles.loc[
            valid_transitions,
            "zero_step_pct",
        ],
        expected_zero_pct,
        rtol=1e-6,
        atol=1e-8,
    ):

        raise ValueError(
            f"Site {site}: inconsistent zero-step percentage"
        )

    profiles.loc[
        ~valid_transitions,
        "zero_step_pct",
    ] = np.nan

    profiles["site_id"] = site

    checks["site_id"] = site

    issues["site_id"] = site

    print(
        f"Site {site}: "
        f"{len(profiles)} profiles | "
        f"{profiles['trace_count'].sum():,} traces | "
        f"{len(checks):,} QA checks"
    )

    return profiles, checks, issues


# ============================================================
# SITE-LEVEL STATISTICS
# ============================================================

def site_summary(profiles, checks):

    rows = []

    for site, group in profiles.groupby("site_id"):

        site_checks = checks.loc[
            checks["site_id"] == site
        ]

        counts = site_checks[
            "status"
        ].value_counts()

        transitions = group[
            "coordinate_transitions"
        ].sum()

        zero_steps = group[
            "zero_step_count"
        ].sum()

        samples = group[
            "amplitude_samples"
        ].sum()

        limits = group[
            "limit_samples"
        ].sum()

        warning_count = counts.get(
            "WARNING",
            0,
        )

        signal_warning_profiles = (
            group["signal_analysis_status"]
            == "WARNING"
        ).sum()

        rows.append({
            "site_id": site,

            "profiles": len(group),

            "survey_activities":
                group["location_id"].nunique(),

            "traces":
                group["trace_count"].sum(),

            "amplitude_samples":
                samples,

            "nominal_length_m":
                group["nominal_length_m"].sum(),

            "coordinate_transitions":
                transitions,

            "zero_steps":
                zero_steps,

            "weighted_zero_step_pct":
                safe_ratio(
                    zero_steps,
                    transitions,
                    100,
                ),

            "numerical_limit_samples":
                limits,

            "weighted_limit_samples_pct":
                safe_ratio(
                    limits,
                    samples,
                    100,
                ),

            "numerical_limits_per_million":
                safe_ratio(
                    limits,
                    samples,
                    1_000_000,
                ),

            "qa_checks":
                len(site_checks),

            "qa_pass":
                counts.get("PASS", 0),

            "qa_warning":
                warning_count,

            "qa_fail":
                counts.get("FAIL", 0),

            "qa_unknown":
                counts.get("UNKNOWN", 0),

            "qa_warning_pct":
                safe_ratio(
                    warning_count,
                    len(site_checks),
                    100,
                ),

            "signal_warning_profiles":
                signal_warning_profiles,

            "signal_warning_profiles_pct":
                safe_ratio(
                    signal_warning_profiles,
                    len(group),
                    100,
                ),

            "absolute_mapping_pass_profiles": (
                group["absolute_mapping_status"]
                == "PASS"
            ).sum(),

            "quantitative_depth_pass_profiles": (
                group["quantitative_depth_status"]
                == "PASS"
            ).sum(),
        })

    return pd.DataFrame(rows)


# ============================================================
# DESCRIPTIVE STATISTICS
# ============================================================

def descriptive_statistics(profiles):

    rows = []

    for site, group in profiles.groupby("site_id"):

        for metric in METRICS:

            values = pd.to_numeric(
                group[metric],
                errors="coerce",
            )

            values = values.replace(
                [np.inf, -np.inf],
                np.nan,
            ).dropna()

            if values.empty:

                rows.append({
                    "site_id": site,
                    "metric": metric,
                    "n": 0,
                    "missing": len(group),
                })

                continue

            q1 = values.quantile(0.25)

            q3 = values.quantile(0.75)

            rows.append({
                "site_id": site,
                "metric": metric,
                "n": len(values),
                "missing": len(group) - len(values),
                "mean": values.mean(),
                "median": values.median(),
                "std": values.std(ddof=1),
                "min": values.min(),
                "p05": values.quantile(0.05),
                "q1": q1,
                "q3": q3,
                "iqr": q3 - q1,
                "p95": values.quantile(0.95),
                "max": values.max(),
            })

    return pd.DataFrame(rows)


# ============================================================
# SURVEY-ACTIVITY AGGREGATION
# ============================================================

def activity_summary(profiles):

    rows = []

    groups = profiles.groupby(
        [
            "site_id",
            "location_id",
        ]
    )

    for (site, activity), group in groups:

        transitions = group[
            "coordinate_transitions"
        ].sum()

        samples = group[
            "amplitude_samples"
        ].sum()

        rows.append({
            "site_id": site,

            "location_id": activity,

            "profiles": len(group),

            "traces":
                group["trace_count"].sum(),

            "amplitude_samples":
                samples,

            "nominal_length_m":
                group["nominal_length_m"].sum(),

            "weighted_zero_step_pct":
                safe_ratio(
                    group["zero_step_count"].sum(),
                    transitions,
                    100,
                ),

            "numerical_limits_per_million":
                safe_ratio(
                    group["limit_samples"].sum(),
                    samples,
                    1_000_000,
                ),

            "median_unique_position_pct":
                group["unique_position_pct"].median(),

            "median_nominal_to_native_ratio":
                group[
                    "nominal_to_native_ratio"
                ].median(),
        })

    return pd.DataFrame(rows)


# ============================================================
# QA RULE ANALYSIS
# ============================================================

def rule_summary(checks):

    result = (
        checks.groupby(
            [
                "site_id",
                "dimension",
                "rule_id",
                "status",
            ]
        )
        .size()
        .rename("count")
        .reset_index()
    )

    totals = result.groupby(
        [
            "site_id",
            "rule_id",
        ]
    )["count"].transform("sum")

    result["percentage"] = (
        100 * result["count"] / totals
    )

    return result


# ============================================================
# EXPLORATORY CORRELATION
# ============================================================

def correlation_analysis(profiles, activities):

    rows = []

    configurations = [
        (
            "profile",
            profiles,
            [
                (
                    "nominal_length_m",
                    "unique_position_pct",
                ),
                (
                    "nominal_length_m",
                    "zero_step_pct",
                ),
                (
                    "zero_step_pct",
                    "numerical_limits_per_million",
                ),
                (
                    "rms_amplitude",
                    "numerical_limits_per_million",
                ),
            ],
        ),
        (
            "survey_activity",
            activities,
            [
                (
                    "weighted_zero_step_pct",
                    "numerical_limits_per_million",
                ),
            ],
        ),
    ]

    for level, frame, pairs in configurations:

        groups = list(
            frame.groupby("site_id")
        )

        groups.append(
            ("ALL", frame)
        )

        for site, group in groups:

            for x, y in pairs:

                valid = (
                    group[[x, y]]
                    .replace(
                        [np.inf, -np.inf],
                        np.nan,
                    )
                    .dropna()
                )

                rho = np.nan

                if (
                    len(valid) >= 3
                    and valid[x].nunique() > 1
                    and valid[y].nunique() > 1
                ):

                    result = spearmanr(
                        valid[x],
                        valid[y],
                    )

                    rho = float(
                        result.statistic
                    )

                rows.append({
                    "site_id": site,

                    "analysis_level": level,

                    "variable_x": x,

                    "variable_y": y,

                    "n": len(valid),

                    "spearman_rho": rho,

                    "interpretation":
                        "Exploratory descriptive association",
                })

    return pd.DataFrame(rows)


# ============================================================
# FIGURE UTILITIES
# ============================================================

def save_figure(fig, filename):

    fig.tight_layout()

    fig.savefig(
        FIGURES / filename,
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)


def finite_values(series):

    return (
        pd.to_numeric(
            series,
            errors="coerce",
        )
        .replace(
            [np.inf, -np.inf],
            np.nan,
        )
        .dropna()
        .to_numpy()
    )


# ============================================================
# BOXPLOT
# ============================================================

def create_boxplot(
    profiles,
    metric,
    ylabel,
    filename,
):

    sites = sorted(
        profiles["site_id"].unique()
    )

    values = [
        finite_values(
            profiles.loc[
                profiles["site_id"] == site,
                metric,
            ]
        )
        for site in sites
    ]

    labels = [
        f"{site}\n(n={len(data)})"
        for site, data in zip(
            sites,
            values,
        )
    ]

    fig, ax = plt.subplots(
        figsize=(10, 6)
    )

    ax.boxplot(
        values,
        tick_labels=labels,
        showmeans=True,
        whis=1.5,
        medianprops={
            "color": "tab:orange",
        },
        meanprops={
            "marker": "^",
            "markerfacecolor": "tab:green",
            "markeredgecolor": "tab:green",
        },
        flierprops={
            "marker": "o",
            "markerfacecolor": "none",
            "markeredgecolor": "black",
        },
    )

    legend_elements = [
        Line2D(
            [0],
            [0],
            color="tab:orange",
            label="Median",
        ),
        Line2D(
            [0],
            [0],
            marker="^",
            color="tab:green",
            linestyle="None",
            label="Mean",
        ),
        Line2D(
            [0],
            [0],
            marker="o",
            markerfacecolor="none",
            markeredgecolor="black",
            linestyle="None",
            label="Outside 1.5 x IQR fences",
        ),
    ]

    ax.legend(
        handles=legend_elements,
        loc="best",
        fontsize=8,
    )

    ax.set_xlabel("Survey site")

    ax.set_ylabel(ylabel)

    ax.set_title(
        f"Cross-site distribution: {ylabel}"
    )

    ax.grid(
        axis="y",
        alpha=0.25,
    )

    if metric in {
        "zero_step_pct",
        "unique_position_pct",
    }:

        ax.set_ylim(0, 105)

    else:

        ax.set_ylim(bottom=0)

    save_figure(
        fig,
        filename,
    )


# ============================================================
# EMPIRICAL CUMULATIVE DISTRIBUTION
# ============================================================

def create_ecdf(
    profiles,
    metric,
    xlabel,
    filename,
):

    fig, ax = plt.subplots(
        figsize=(10, 6)
    )

    all_values = finite_values(
        profiles[metric]
    )

    if len(all_values) == 0:

        ax.text(
            0.5,
            0.5,
            "No finite observations",
            transform=ax.transAxes,
            ha="center",
        )

        save_figure(
            fig,
            filename,
        )

        return

    x_min = 0

    x_max = (
        100
        if metric == "zero_step_pct"
        else max(
            float(all_values.max()),
            1,
        ) * 1.05
    )

    for site, group in profiles.groupby("site_id"):

        values = np.sort(
            finite_values(
                group[metric]
            )
        )

        if len(values) == 0:
            continue

        probability = (
            np.arange(
                1,
                len(values) + 1,
            )
            / len(values)
        )

        ax.step(
            np.r_[
                x_min,
                values,
                x_max,
            ],
            np.r_[
                0,
                probability,
                1.0,
            ],
            where="post",
            label=(
                f"Site {site} "
                f"(n={len(values)})"
            ),
        )

    ax.set_xlabel(xlabel)

    ax.set_ylabel(
        "Empirical cumulative probability"
    )

    ax.set_title(
        f"Cross-site ECDF: {xlabel}"
    )

    ax.set_xlim(
        x_min,
        x_max,
    )

    ax.set_ylim(
        -0.02,
        1.02,
    )

    ax.legend(
        loc="best"
    )

    ax.grid(
        alpha=0.25
    )

    save_figure(
        fig,
        filename,
    )


# ============================================================
# CROSS-SITE DASHBOARD
# ============================================================

def create_site_dashboard(summary):

    summary = summary.copy()

    summary["qa_warning_pct"] = (
        100
        * summary["qa_warning"]
        / summary["qa_checks"]
    )

    fig, axes = plt.subplots(
        2,
        2,
        figsize=(13, 10),
    )

    configurations = [
        (
            "profiles",
            "Number of profiles",
            "Profiles",
            "{:.0f}",
        ),
        (
            "weighted_zero_step_pct",
            "Weighted coordinate redundancy",
            "Zero-coordinate transitions (%)",
            "{:.2f}",
        ),
        (
            "numerical_limits_per_million",
            "Normalized numerical-limit frequency",
            "Samples per million",
            "{:.2f}",
        ),
        (
            "qa_warning_pct",
            "Normalized QA warning frequency",
            "Warning executions (%)",
            "{:.2f}",
        ),
    ]

    for ax, (
        column,
        title,
        ylabel,
        fmt,
    ) in zip(
        axes.flat,
        configurations,
    ):

        bars = ax.bar(
            summary["site_id"],
            summary[column],
        )

        labels = [
            fmt.format(value)
            if np.isfinite(value)
            else "N/A"
            for value in summary[column]
        ]

        ax.bar_label(
            bars,
            labels=labels,
            padding=4,
            fontsize=9,
        )

        ax.set_title(title)

        ax.set_xlabel(
            "Survey site"
        )

        ax.set_ylabel(ylabel)

        ax.grid(
            axis="y",
            alpha=0.25,
        )

        if column == "weighted_zero_step_pct":

            ax.set_ylim(
                0,
                105,
            )

        else:

            finite = finite_values(
                summary[column]
            )

            maximum = (
                max(
                    float(finite.max()),
                    1,
                )
                if len(finite)
                else 1
            )

            ax.set_ylim(
                0,
                maximum * 1.18,
            )

    fig.suptitle(
        "Cross-site GPR data quality assessment",
        fontsize=16,
    )

    save_figure(
        fig,
        "cross_site_quality_dashboard.png",
    )


# ============================================================
# SURVEY-ACTIVITY SCATTER
# ============================================================

def create_activity_scatter(activities):

    fig, ax = plt.subplots(
        figsize=(11, 7)
    )

    labels = []

    target_x = []

    target_y = []

    for site, group in activities.groupby("site_id"):

        valid = group.loc[
            np.isfinite(
                group["weighted_zero_step_pct"]
            )
            & np.isfinite(
                group["numerical_limits_per_million"]
            )
        ]

        if valid.empty:
            continue

        ax.scatter(
            valid["weighted_zero_step_pct"],
            valid["numerical_limits_per_million"],
            label=f"Site {site}",
            s=55,
            alpha=0.8,
        )

        for _, row in valid.iterrows():

            x = row[
                "weighted_zero_step_pct"
            ]

            y = row[
                "numerical_limits_per_million"
            ]

            label = ax.text(
                x,
                y,
                row["location_id"],
                fontsize=8,
            )

            labels.append(label)

            target_x.append(x)

            target_y.append(y)

    ax.set_xlabel(
        "Zero-coordinate transitions (%)"
    )

    ax.set_ylabel(
        "Numerical-limit samples per million"
    )

    ax.set_title(
        "Survey-activity quality heterogeneity"
    )

    ax.set_xlim(
        0,
        105,
    )

    ax.set_ylim(
        bottom=0
    )

    if labels:

        ax.legend(
            loc="upper left"
        )

    ax.grid(
        alpha=0.25
    )

    fig.tight_layout()

    fig.canvas.draw()

    if labels:

        # Preserve the caller's NumPy random state.
        # Use a fixed seed for label displacement.

        random_state = np.random.get_state()

        np.random.seed(42)

        try:

            adjust_text(
                labels,
                x=target_x,
                y=target_y,
                target_x=target_x,
                target_y=target_y,
                ax=ax,
                ensure_inside_axes=True,
                iter_lim=500,
                arrowprops={
                    "arrowstyle": "-",
                    "color": "gray",
                    "lw": 0.6,
                },
            )

        finally:

            np.random.set_state(
                random_state
            )

    # Do not recalculate the layout after
    # adjusting label positions.

    fig.savefig(
        FIGURES / "survey_activity_quality_scatter.png",
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)


# ============================================================
# SOFTWARE ENVIRONMENT
# ============================================================

def software_environment():

    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scipy": scipy.__version__,
        "matplotlib": matplotlib.__version__,
        "adjustText": version("adjustText"),
    }


# ============================================================
# REPORT GENERATION
# ============================================================

def build_report(
    sites,
    profiles,
    checks,
    activities,
):

    status_counts = checks[
        "status"
    ].value_counts()

    total_transitions = int(
        profiles[
            "coordinate_transitions"
        ].sum()
    )

    total_zero_steps = int(
        profiles[
            "zero_step_count"
        ].sum()
    )

    total_samples = int(
        profiles[
            "amplitude_samples"
        ].sum()
    )

    total_limit_samples = int(
        profiles[
            "limit_samples"
        ].sum()
    )

    weighted_zero_pct = safe_ratio(
        total_zero_steps,
        total_transitions,
        100,
    )

    if not np.isfinite(weighted_zero_pct):
        weighted_zero_pct = None

    return {
        "analysis_version":
            ANALYSIS_VERSION,

        "qa_rule_version":
            QA_RULE_VERSION,

        "software_environment":
            software_environment(),

        "sites":
            sorted(sites),

        "total_sites":
            len(sites),

        "total_profiles":
            len(profiles),

        "total_survey_activities":
            len(activities),

        "total_traces":
            int(
                profiles["trace_count"].sum()
            ),

        "total_amplitude_samples":
            total_samples,

        "total_nominal_length_m":
            float(
                profiles["nominal_length_m"].sum()
            ),

        "total_qa_checks":
            len(checks),

        "qa_checks_per_profile":
            EXPECTED_RULE_COUNT,

        "qa_status_counts": {
            status: int(
                status_counts.get(
                    status,
                    0,
                )
            )
            for status in STATUSES
        },

        "qa_status_percentages": {
            status: float(
                100
                * status_counts.get(
                    status,
                    0,
                )
                / len(checks)
            )
            for status in STATUSES
        },

        "total_numerical_limit_samples":
            total_limit_samples,

        "weighted_numerical_limits_per_million":
            float(
                safe_ratio(
                    total_limit_samples,
                    total_samples,
                    1_000_000,
                )
            ),

        "total_coordinate_transitions":
            total_transitions,

        "total_zero_coordinate_steps":
            total_zero_steps,

        "weighted_zero_coordinate_step_pct":
            weighted_zero_pct,

        "signal_warning_profiles":
            int(
                (
                    profiles["signal_analysis_status"]
                    == "WARNING"
                ).sum()
            ),

        "absolute_mapping_pass_profiles":
            int(
                (
                    profiles["absolute_mapping_status"]
                    == "PASS"
                ).sum()
            ),

        "quantitative_depth_pass_profiles":
            int(
                (
                    profiles["quantitative_depth_status"]
                    == "PASS"
                ).sum()
            ),

        "limitations": [
            "Exploratory cross-site assessment",

            "Profiles nested within survey activities",

            "Survey activities nested within sites",

            "No assumption of independent profiles",

            "No confirmatory statistical inference",

            "Correlations do not establish causation",

            "Numerical limits do not prove clipping",

            "Repeated coordinates do not prove stationary acquisition",

            "Absolute coordinate accuracy remains unverified",

            "Native coordinate scale remains unverified",

            "Nominal survey lengths are not independently verified metric lengths",

            "No field utility detection accuracy established",

            "QA warning frequencies depend on the selected rule set",

            "Sites are not a randomized sample of survey conditions",

            "Software environment recorded for the cross-site analysis only",
        ],
    }


# ============================================================
# MAIN
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Exploratory cross-site "
            "GPR quality analysis"
        )
    )

    parser.add_argument(
        "--site",
        action="append",
        nargs=2,
        metavar=(
            "SITE_ID",
            "PROJECT_PATH",
        ),
        help=(
            "Specify site and project directory"
        ),
    )

    args = parser.parse_args()

    if args.site:

        site_ids = [
            site
            for site, _ in args.site
        ]

        if len(site_ids) != len(set(site_ids)):

            raise ValueError(
                "Duplicate site identifiers"
            )

        sites = {
            site: Path(path).resolve()
            for site, path in args.site
        }

    else:

        sites = DEFAULT_SITES.copy()

    if len(
        {
            path.resolve()
            for path in sites.values()
        }
    ) != len(sites):

        raise ValueError(
            "Duplicate project directories"
        )

    for directory in [
        TABLES,
        FIGURES,
        REPORTS,
    ]:

        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

    print("=" * 75)

    print(
        "CROSS-SITE GPR QUALITY ANALYSIS"
    )

    print(
        f"Analysis version: {ANALYSIS_VERSION}"
    )

    print(
        f"QA rule version: {QA_RULE_VERSION}"
    )

    print("=" * 75)

    profile_frames = []

    check_frames = []

    issue_frames = []

    for site, root in sites.items():

        profiles, checks, issues = load_site(
            site,
            root,
        )

        profile_frames.append(
            profiles
        )

        check_frames.append(
            checks
        )

        issue_frames.append(
            issues
        )

    profiles = pd.concat(
        profile_frames,
        ignore_index=True,
    )

    checks = pd.concat(
        check_frames,
        ignore_index=True,
    )

    issues = pd.concat(
        issue_frames,
        ignore_index=True,
    )

    combined_keys = [
        "site_id",
        "location_id",
        "profile_id",
    ]

    if profiles.duplicated(
        combined_keys
    ).any():

        raise ValueError(
            "Duplicate combined profile identifiers"
        )

    site_rule_sets = checks.groupby(
        "site_id"
    )["rule_id"].agg(
        lambda values: frozenset(values)
    )

    if len(set(site_rule_sets)) != 1:

        raise ValueError(
            "Different QA rule sets across sites"
        )

    if len(checks) != (
        len(profiles)
        * EXPECTED_RULE_COUNT
    ):

        raise ValueError(
            "Combined QA check count mismatch"
        )

    summary = site_summary(
        profiles,
        checks,
    )

    descriptive = descriptive_statistics(
        profiles
    )

    activities = activity_summary(
        profiles
    )

    rules = rule_summary(
        checks
    )

    correlations = correlation_analysis(
        profiles,
        activities,
    )

    outputs = {
        "cross_site_profiles.csv":
            profiles,

        "cross_site_summary.csv":
            summary,

        "cross_site_descriptive_statistics.csv":
            descriptive,

        "cross_site_activity_summary.csv":
            activities,

        "cross_site_qa_rule_summary.csv":
            rules,

        "cross_site_correlations.csv":
            correlations,

        "cross_site_all_checks.csv":
            checks,

        "cross_site_issue_register.csv":
            issues,
    }

    for filename, frame in outputs.items():

        frame.to_csv(
            TABLES / filename,
            index=False,
        )

    create_site_dashboard(
        summary
    )

    create_boxplot(
        profiles,
        "zero_step_pct",
        "Zero-coordinate transitions (%)",
        "coordinate_redundancy_boxplot.png",
    )

    create_boxplot(
        profiles,
        "numerical_limits_per_million",
        "Numerical-limit samples per million",
        "numerical_limits_boxplot.png",
    )

    create_boxplot(
        profiles,
        "unique_position_pct",
        "Unique recorded positions (%)",
        "unique_positions_boxplot.png",
    )

    create_ecdf(
        profiles,
        "zero_step_pct",
        "Zero-coordinate transitions (%)",
        "coordinate_redundancy_ecdf.png",
    )

    create_ecdf(
        profiles,
        "numerical_limits_per_million",
        "Numerical-limit samples per million",
        "numerical_limits_ecdf.png",
    )

    create_activity_scatter(
        activities
    )

    report = build_report(
        sites,
        profiles,
        checks,
        activities,
    )

    with open(
        REPORTS / "cross_site_analysis_summary.json",
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            allow_nan=False,
        )

    print("\nSITE SUMMARY")

    print("=" * 75)

    print(
        summary.to_string(
            index=False
        )
    )

    print("\nCOMBINED SUMMARY")

    print("=" * 75)

    print(
        json.dumps(
            report,
            indent=4,
        )
    )

    print(
        "\nCROSS-SITE ANALYSIS COMPLETED"
    )

    print(
        f"Tables: {TABLES}"
    )

    print(
        f"Figures: {FIGURES}"
    )

    print(
        f"Reports: {REPORTS}"
    )


if __name__ == "__main__":

    main()