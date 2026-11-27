"""
Unit tests for cross-site GPR quality analysis.
"""

from pathlib import Path
import importlib.util

import numpy as np
import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]

SCRIPT = ROOT / "src" / "14_cross_site_quality_analysis.py"

spec = importlib.util.spec_from_file_location(
    "cross_site_analysis",
    SCRIPT,
)

analysis = importlib.util.module_from_spec(spec)

spec.loader.exec_module(analysis)


@pytest.mark.parametrize(
    "numerator, denominator, scale, expected",
    [
        (5, 10, 1, 0.5),
        (5, 10, 100, 50.0),
        (1, 1000, 1_000_000, 1000.0),
        (0, 10, 100, 0.0),
    ],
)
def test_safe_ratio(
    numerator,
    denominator,
    scale,
    expected,
):
    assert analysis.safe_ratio(
        numerator,
        denominator,
        scale,
    ) == pytest.approx(expected)


def test_zero_denominator():

    assert np.isnan(
        analysis.safe_ratio(1, 0)
    )


def test_finite_values():

    values = pd.Series(
        [1, 2, np.nan, np.inf, -np.inf, 3]
    )

    result = analysis.finite_values(values)

    np.testing.assert_array_equal(
        result,
        [1, 2, 3],
    )


def test_profile_keys():

    frame = pd.DataFrame({
        "location_id": ["04.1", "04.1"],
        "profile_id": ["Path1", "Path2"],
    })

    assert analysis.profile_keys(frame) == {
        ("04.1", "Path1"),
        ("04.1", "Path2"),
    }


def test_select_columns():

    frame = pd.DataFrame({
        "location_id": ["04.1"],
        "profile_id": ["Path1"],
        "trace_count": [100],
        "extra": [10],
    })

    result = analysis.select_columns(
        frame,
        ["trace_count"],
    )

    assert list(result.columns) == [
        "location_id",
        "profile_id",
        "trace_count",
    ]


def test_missing_required_column():

    frame = pd.DataFrame({
        "location_id": ["04.1"],
        "profile_id": ["Path1"],
    })

    with pytest.raises(ValueError):

        analysis.select_columns(
            frame,
            ["trace_count"],
        )


def test_missing_file(tmp_path):

    with pytest.raises(FileNotFoundError):

        analysis.read_table(
            tmp_path / "missing.csv"
        )


def test_duplicate_profile_identifiers(tmp_path):

    path = tmp_path / "profiles.csv"

    pd.DataFrame({
        "location_id": ["04.1", "04.1"],
        "profile_id": ["Path1", "Path1"],
    }).to_csv(path, index=False)

    with pytest.raises(ValueError):

        analysis.read_table(
            path,
            unique=True,
        )


def test_missing_profile_identifier(tmp_path):

    path = tmp_path / "profiles.csv"

    pd.DataFrame({
        "location_id": ["04.1"],
        "profile_id": [None],
    }).to_csv(path, index=False)

    with pytest.raises(ValueError):

        analysis.read_table(path)


@pytest.fixture
def sample_profiles():

    return pd.DataFrame({
        "site_id": ["04", "04"],
        "location_id": ["04.1", "04.1"],
        "profile_id": ["Path1", "Path2"],
        "trace_count": [101, 301],
        "coordinate_transitions": [100, 300],
        "zero_step_count": [20, 240],
        "amplitude_samples": [51712, 154112],
        "limit_samples": [10, 30],
        "nominal_length_m": [2.0, 6.0],
        "unique_position_pct": [80.0, 20.0],
        "nominal_to_native_ratio": [2.0, 4.0],
        "signal_analysis_status": [
            "PASS",
            "WARNING",
        ],
        "absolute_mapping_status": [
            "UNKNOWN",
            "UNKNOWN",
        ],
        "quantitative_depth_status": [
            "UNKNOWN",
            "UNKNOWN",
        ],
    })


def test_weighted_coordinate_redundancy(
    sample_profiles,
):

    result = analysis.activity_summary(
        sample_profiles
    )

    # Weighted percentage:
    # (20 + 240) / (100 + 300) = 65%

    assert result.iloc[0][
        "weighted_zero_step_pct"
    ] == pytest.approx(65.0)


def test_weighted_numerical_limit_frequency(
    sample_profiles,
):

    result = analysis.activity_summary(
        sample_profiles
    )

    expected = (
        40 / 205824 * 1_000_000
    )

    assert result.iloc[0][
        "numerical_limits_per_million"
    ] == pytest.approx(expected)


def test_activity_aggregation(
    sample_profiles,
):

    result = analysis.activity_summary(
        sample_profiles
    )

    row = result.iloc[0]

    assert len(result) == 1
    assert row["profiles"] == 2
    assert row["traces"] == 402
    assert row["amplitude_samples"] == 205824
    assert row["nominal_length_m"] == 8.0


def test_normalized_warning_frequency(
    sample_profiles,
):

    checks = pd.DataFrame({
        "site_id": ["04"] * 4,
        "status": [
            "PASS",
            "PASS",
            "WARNING",
            "UNKNOWN",
        ],
    })

    result = analysis.site_summary(
        sample_profiles,
        checks,
    )

    row = result.iloc[0]

    assert row["qa_checks"] == 4

    assert row["qa_warning_pct"] == (
        pytest.approx(25.0)
    )

    assert row["signal_warning_profiles_pct"] == (
        pytest.approx(50.0)
    )


def test_unknown_is_not_approval(
    sample_profiles,
):

    checks = pd.DataFrame({
        "site_id": ["04", "04"],
        "status": ["UNKNOWN", "UNKNOWN"],
    })

    result = analysis.site_summary(
        sample_profiles,
        checks,
    )

    row = result.iloc[0]

    assert row[
        "absolute_mapping_pass_profiles"
    ] == 0

    assert row[
        "quantitative_depth_pass_profiles"
    ] == 0


def test_rule_status_percentages():

    checks = pd.DataFrame({
        "site_id": ["04"] * 4,
        "dimension": ["signal"] * 4,
        "rule_id": ["SIG02"] * 4,
        "status": [
            "PASS",
            "WARNING",
            "WARNING",
            "WARNING",
        ],
    })

    result = analysis.rule_summary(checks)

    warning = result.loc[
        result["status"] == "WARNING"
    ].iloc[0]

    assert warning["count"] == 3

    assert warning["percentage"] == (
        pytest.approx(75.0)
    )

    assert result["percentage"].sum() == (
        pytest.approx(100.0)
    )