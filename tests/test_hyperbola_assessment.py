from pathlib import Path
import importlib
import sys

import numpy as np
import pytest


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT / "src"),
)

model = importlib.import_module(
    "10_hyperbola_assessment"
)


def test_hyperbola_apex():

    result = model.hyperbola_time(
        np.array([2.0]),
        x0=2.0,
        t0=10.0,
        velocity=0.1,
    )

    assert result[0] == pytest.approx(10.0)


def test_hyperbola_symmetry():

    result = model.hyperbola_time(
        np.array([1.5, 2.0, 2.5]),
        x0=2.0,
        t0=10.0,
        velocity=0.1,
    )

    assert result[0] == pytest.approx(
        result[2]
    )

    assert result[1] < result[0]


def test_hyperbola_analytical_solution():

    result = model.hyperbola_time(
        np.array([0.5]),
        x0=0.0,
        t0=10.0,
        velocity=0.1,
    )

    expected = np.sqrt(200.0)

    assert result[0] == pytest.approx(
        expected
    )


def test_preprocessing_preserves_shape():

    rng = np.random.default_rng(42)

    raw = rng.normal(
        size=(101, 512)
    )

    processed = model.preprocess(raw)

    assert processed.shape == raw.shape

    assert np.isfinite(processed).all()


def test_preprocessing_preserves_input():

    rng = np.random.default_rng(42)

    raw = rng.normal(
        size=(101, 512)
    )

    original = raw.copy()

    model.preprocess(raw)

    np.testing.assert_array_equal(
        raw,
        original,
    )


def test_constant_signal_removal():

    raw = np.full(
        (101, 512),
        100.0,
    )

    processed = model.preprocess(raw)

    np.testing.assert_allclose(
        processed,
        0.0,
        atol=1e-10,
    )


def test_score_is_finite():

    rng = np.random.default_rng(42)

    signal = rng.normal(
        size=(101, 512)
    )

    score = model.build_score(signal)

    assert score.shape == signal.shape

    assert np.isfinite(score).all()

    assert score.min() >= -5.0

    assert score.max() <= 15.0


def test_zero_signal_score():

    signal = np.zeros(
        (101, 512)
    )

    score = model.build_score(signal)

    assert np.isfinite(score).all()

    np.testing.assert_allclose(
        score,
        0.0,
    )


def test_curve_sampling():

    score = np.tile(
        np.arange(512, dtype=float),
        (101, 1),
    )

    indices = np.array(
        [20, 21, 22]
    )

    dt = 0.098

    times = np.array(
        [10, 20, 30]
    ) * dt

    result = model.sample_curve(
        score,
        indices,
        times,
        dt,
    )

    np.testing.assert_allclose(
        result,
        [10, 20, 30],
        atol=1e-8,
    )


def test_insufficient_spatial_coverage():

    score = np.zeros(
        (101, 512)
    )

    result = model.assess_candidate(
        score,
        trace_index=5,
        sample_index=100,
        dt=0.098,
    )

    assert not result[
        "hyperbola_supported"
    ]

    assert result[
        "assessment_status"
    ] == "Insufficient spatial coverage"


def test_zero_signal_rejected():

    score = np.zeros(
        (101, 512)
    )

    result = model.assess_candidate(
        score,
        trace_index=50,
        sample_index=100,
        dt=0.098,
    )

    assert not result[
        "hyperbola_supported"
    ]


def test_synthetic_hyperbola_supported():

    dx = 0.02
    dt = 0.098

    x = np.arange(201) * dx
    t = np.arange(512) * dt

    true_x = 2.0
    true_t = 10.0
    true_v = 0.10

    curve = model.hyperbola_time(
        x,
        true_x,
        true_t,
        true_v,
    )

    score = 10.0 * np.exp(
        -0.5 * (
            (
                t[None, :]
                - curve[:, None]
            ) / 0.20
        )**2
    )

    result = model.assess_candidate(
        score,
        trace_index=100,
        sample_index=round(true_t / dt),
        dt=dt,
    )

    assert result[
        "hyperbola_supported"
    ]

    assert result[
        "fitted_velocity_m_ns"
    ] == pytest.approx(
        true_v,
        abs=0.015,
    )

    assert result[
        "apex_distance_m"
    ] == pytest.approx(
        true_x,
        abs=0.08,
    )


def test_horizontal_reflection_rejected():

    t = np.arange(512) * 0.098

    response = 10.0 * np.exp(
        -0.5 * (
            (t - 10.0) / 0.20
        )**2
    )

    score = np.tile(
        response,
        (201, 1),
    )

    result = model.assess_candidate(
        score,
        trace_index=100,
        sample_index=round(10.0 / 0.098),
        dt=0.098,
    )

    assert not result[
        "hyperbola_supported"
    ]