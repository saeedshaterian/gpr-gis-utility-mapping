
from pathlib import Path
import importlib.util
import hashlib
import struct

import numpy as np
import pytest


ROOT = Path(__file__).resolve().parents[1]

MODULE_PATH = (
    ROOT / "src"
    / "12_fieldwork_quality_assurance.py"
)

spec = importlib.util.spec_from_file_location(
    "fieldwork_qa",
    MODULE_PATH,
)

qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)


def create_test_segy(
    path,
    traces,
    binary_interval=98,
    trace_interval=98,
    format_code=3,
    trace_sample_count=None,
):

    matrix = np.asarray(
        traces,
        dtype="<i2",
    )

    n_traces, n_samples = matrix.shape

    textual = b" " * 3200
    binary = bytearray(400)

    struct.pack_into(
        "<H", binary, 16, binary_interval
    )

    struct.pack_into(
        "<H", binary, 20, n_samples
    )

    struct.pack_into(
        "<H", binary, 24, format_code
    )

    struct.pack_into(
        "<h", binary, 304, 0
    )

    with path.open("wb") as stream:

        stream.write(textual)
        stream.write(binary)

        for index in range(n_traces):

            header = bytearray(240)

            struct.pack_into(
                "<H",
                header,
                114,
                (
                    n_samples
                    if trace_sample_count is None
                    else trace_sample_count
                ),
            )

            struct.pack_into(
                "<H",
                header,
                116,
                trace_interval,
            )

            stream.write(header)
            stream.write(
                matrix[index].tobytes()
            )

    return path


@pytest.mark.parametrize(
    "statuses,expected",
    [
        (["PASS", "PASS"], "PASS"),
        (["PASS", "WARNING"], "WARNING"),
        (["PASS", "UNKNOWN"], "UNKNOWN"),
        (["WARNING", "UNKNOWN"], "UNKNOWN"),
        (["PASS", "FAIL"], "FAIL"),
        (["FAIL", "UNKNOWN"], "FAIL"),
        ([], "UNKNOWN"),
    ],
)
def test_status_aggregation(
    statuses,
    expected,
):

    assert (
        qa.aggregate_status(statuses)
        == expected
    )


@pytest.mark.parametrize(
    "value,expected",
    [
        ("True", True),
        ("False", False),
        ("1", True),
        ("0", False),
        ("unverified", None),
        (None, None),
        (np.nan, None),
    ],
)
def test_boolean_parsing(
    value,
    expected,
):

    assert qa.parse_bool(value) is expected


@pytest.mark.parametrize(
    "value,expected",
    [
        ("98", 98.0),
        ("0.098", 0.098),
        ("invalid", None),
        (None, None),
        (np.nan, None),
        (np.inf, None),
    ],
)
def test_numeric_parsing(
    value,
    expected,
):

    assert qa.numeric(value) == expected


def test_valid_raw_segy(tmp_path):

    path = create_test_segy(
        tmp_path / "valid.sgy",
        [
            [1, 2, 3, 4],
            [-4, -3, -2, -1],
        ],
    )

    result = qa.inspect_raw_signal(path)

    assert result["trace_count"] == 2
    assert result["samples_per_trace"] == 4
    assert result["constant_traces"] == 0
    assert result["all_zero_traces"] == 0
    assert result["limit_samples"] == 0


def test_constant_and_zero_traces(tmp_path):

    path = create_test_segy(
        tmp_path / "constant.sgy",
        [
            [0, 0, 0, 0],
            [7, 7, 7, 7],
            [1, 2, 3, 4],
        ],
    )

    result = qa.inspect_raw_signal(path)

    assert result["constant_traces"] == 2
    assert result["all_zero_traces"] == 1


def test_potential_saturation(tmp_path):

    path = create_test_segy(
        tmp_path / "limits.sgy",
        [
            [-32768, 1, 2, 32767],
            [1, 2, 3, 4],
        ],
    )

    result = qa.inspect_raw_signal(path)

    assert result["limit_samples"] == 2
    assert result["traces_with_limit_samples"] == 1

    assert result["limit_samples_pct"] == (
        pytest.approx(25.0)
    )


def test_sampling_interval_discrepancy(
    tmp_path,
):

    path = create_test_segy(
        tmp_path / "interval.sgy",
        [[1, 2, 3, 4]],
        binary_interval=98,
        trace_interval=97,
    )

    result = qa.inspect_raw_signal(path)

    assert result["binary_interval_ps"] == 98
    assert result["trace_intervals_ps"] == [97]


def test_trace_sample_count_discrepancy(
    tmp_path,
):

    path = create_test_segy(
        tmp_path / "sample_count.sgy",
        [[1, 2, 3, 4]],
        trace_sample_count=3,
    )

    result = qa.inspect_raw_signal(path)

    assert result["samples_per_trace"] == 4
    assert result["trace_sample_counts"] == [3]


def test_truncated_segy(tmp_path):

    path = create_test_segy(
        tmp_path / "truncated.sgy",
        [[1, 2, 3, 4]],
    )

    path.write_bytes(
        path.read_bytes()[:-1]
    )

    with pytest.raises(
        ValueError,
        match="File size inconsistent",
    ):

        qa.inspect_raw_signal(path)


def test_incomplete_header(tmp_path):

    path = tmp_path / "bad_header.sgy"

    path.write_bytes(b"invalid")

    with pytest.raises(
        ValueError,
        match="Incomplete SEG-Y header",
    ):

        qa.inspect_raw_signal(path)


def test_unsupported_sample_format(tmp_path):

    path = create_test_segy(
        tmp_path / "unsupported.sgy",
        [[1, 2, 3, 4]],
        format_code=5,
    )

    with pytest.raises(
        ValueError,
        match="Unsupported sample format",
    ):

        qa.inspect_raw_signal(path)


def test_invalid_sampling_interval(tmp_path):

    path = create_test_segy(
        tmp_path / "zero_interval.sgy",
        [[1, 2, 3, 4]],
        binary_interval=0,
    )

    with pytest.raises(
        ValueError,
        match="Invalid sampling configuration",
    ):

        qa.inspect_raw_signal(path)


def test_file_hashes(tmp_path):

    path = tmp_path / "hash_test.bin"

    content = b"GPR QA/QC research test"

    path.write_bytes(content)

    sha256, md5 = qa.hash_file(path)

    assert sha256 == (
        hashlib.sha256(content).hexdigest()
    )

    assert md5 == (
        hashlib.md5(content).hexdigest()
    )


def test_hash_changes_after_modification(
    tmp_path,
):

    path = tmp_path / "modified.bin"

    path.write_bytes(b"original")

    original = qa.hash_file(path)

    path.write_bytes(b"modified")

    modified = qa.hash_file(path)

    assert original[0] != modified[0]
    assert original[1] != modified[1]
