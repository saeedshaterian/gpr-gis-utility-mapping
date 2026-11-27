
from pathlib import Path
import ast
import hashlib
import json
import struct

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw"
TABLES = ROOT / "outputs" / "tables"
REPORTS = ROOT / "outputs" / "reports"
FIGURES = ROOT / "outputs" / "figures" / "quality"

KEYS = ["location_id", "profile_id"]

RULE_VERSION = "1.0.0"

STATUSES = ["PASS", "WARNING", "FAIL", "UNKNOWN"]

REQUIRED_TABLES = {
    "metadata": "standardized_profile_metadata.csv",
    "geometry": "gis_geometry_quality.csv",
    "processing": "gpr_processing_summary.csv",
    "spatial": "gpr_spatial_profile_audit.csv",
    "signal": "segy_signal_audit.csv",
    "inventory": "raw_file_inventory.csv",
}


def load_table(filename, keys):

    path = TABLES / filename

    if not path.exists():
        raise FileNotFoundError(path)

    df = pd.read_csv(
        path,
        dtype={key: str for key in keys},
    )

    missing = set(keys) - set(df.columns)

    if missing:
        raise ValueError(
            f"{filename}: missing keys {missing}"
        )

    if df[keys].isna().any().any():
        raise ValueError(
            f"{filename}: missing identifiers"
        )

    if df.duplicated(keys).any():
        raise ValueError(
            f"{filename}: duplicate identifiers"
        )

    return df


def parse_bool(value):

    if pd.isna(value):
        return None

    text = str(value).strip().lower()

    if text in {"true", "1"}:
        return True

    if text in {"false", "0"}:
        return False

    return None


def numeric(value):

    try:
        result = float(value)

        return result if np.isfinite(result) else None

    except (TypeError, ValueError):
        return None


def parse_sequence(value):

    try:
        result = ast.literal_eval(str(value))

        if isinstance(result, (list, tuple)):
            return list(result)

    except (ValueError, SyntaxError):
        pass

    return []


def hash_file(path):

    sha256 = hashlib.sha256()
    md5 = hashlib.md5()

    with path.open("rb") as stream:

        for chunk in iter(
            lambda: stream.read(1024 * 1024),
            b"",
        ):
            sha256.update(chunk)
            md5.update(chunk)

    return sha256.hexdigest(), md5.hexdigest()


def aggregate_status(statuses):

    statuses = list(statuses)

    if "FAIL" in statuses:
        return "FAIL"

    if not statuses or "UNKNOWN" in statuses:
        return "UNKNOWN"

    if "WARNING" in statuses:
        return "WARNING"

    return "PASS"


def inspect_raw_signal(path):

    """
    Inspect the documented RadarMap pilot format:
    little-endian SEG-Y, signed Int16,
    fixed-length traces.
    """

    with path.open("rb") as stream:

        header = stream.read(3600)

        if len(header) != 3600:
            raise ValueError("Incomplete SEG-Y header")

        binary = header[3200:3600]

        interval = struct.unpack_from(
            "<H", binary, 16
        )[0]

        samples = struct.unpack_from(
            "<H", binary, 20
        )[0]

        format_code = struct.unpack_from(
            "<H", binary, 24
        )[0]

        extended = struct.unpack_from(
            "<h", binary, 304
        )[0]

        if format_code != 3:
            raise ValueError(
                "Unsupported sample format"
            )

        if samples <= 0 or interval <= 0:
            raise ValueError(
                "Invalid sampling configuration"
            )

        if extended < 0:
            raise ValueError(
                "Variable extended headers unsupported"
            )

        offset = 3600 + extended * 3200
        trace_size = 240 + samples * 2

        payload = path.stat().st_size - offset

        if payload <= 0:
            raise ValueError("No trace payload")

        if payload % trace_size:
            raise ValueError(
                "File size inconsistent with trace layout"
            )

        trace_count = payload // trace_size

        stream.seek(offset)

        amplitudes = []
        trace_intervals = []
        trace_sample_counts = []

        for _ in range(trace_count):

            trace_header = stream.read(240)

            if len(trace_header) != 240:
                raise ValueError(
                    "Incomplete trace header"
                )

            trace_sample_counts.append(
                struct.unpack_from(
                    "<H", trace_header, 114
                )[0]
            )

            trace_intervals.append(
                struct.unpack_from(
                    "<H", trace_header, 116
                )[0]
            )

            data = stream.read(samples * 2)

            if len(data) != samples * 2:
                raise ValueError(
                    "Incomplete trace samples"
                )

            amplitudes.append(
                np.frombuffer(data, dtype="<i2")
            )

    matrix = np.vstack(amplitudes)
    values = matrix.astype(np.float64)

    constant_mask = np.ptp(
        values, axis=1
    ) == 0

    zero_mask = np.all(
        matrix == 0, axis=1
    )

    limit_mask = (
        (matrix == -32768)
        | (matrix == 32767)
    )

    trace_rms = np.sqrt(
        np.mean(values ** 2, axis=1)
    )

    return {
        "trace_count": int(trace_count),
        "samples_per_trace": int(samples),
        "binary_interval_ps": int(interval),
        "trace_intervals_ps": sorted(
            set(trace_intervals)
        ),
        "trace_sample_counts": sorted(
            set(trace_sample_counts)
        ),
        "constant_traces": int(
            constant_mask.sum()
        ),
        "all_zero_traces": int(
            zero_mask.sum()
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
        "median_trace_rms": float(
            np.median(trace_rms)
        ),
        "minimum_trace_rms": float(
            np.min(trace_rms)
        ),
    }


def get_row(df, key):

    if key not in df.index:
        return {}

    return df.loc[key].to_dict()


def assess_profile(path, tables):

    location = path.parent.parent.name
    profile = path.stem

    key = (location, profile)

    relative_path = path.relative_to(
        ROOT
    ).as_posix()

    metadata = get_row(
        tables["metadata"], key
    )

    geometry = get_row(
        tables["geometry"], key
    )

    processing = get_row(
        tables["processing"], key
    )

    spatial = get_row(
        tables["spatial"], key
    )

    signal = get_row(
        tables["signal"], relative_path
    )

    inventory = get_row(
        tables["inventory"], relative_path
    )

    issues = []

    def rule(rule_id, dimension, status,
             observed, criterion):

        issues.append({
            "location_id": location,
            "profile_id": profile,
            "source_file": relative_path,
            "rule_id": rule_id,
            "dimension": dimension,
            "status": status,
            "observed": str(observed),
            "criterion": criterion,
            "rule_version": RULE_VERSION,
        })

    result = {
        "location_id": location,
        "profile_id": profile,
        "source_file": relative_path,
    }

    # 1. Provenance and file integrity

    sha256, md5 = hash_file(path)

    result["sha256"] = sha256
    result["md5"] = md5
    result["size_bytes"] = path.stat().st_size

    expected_md5 = inventory.get("md5")

    if pd.isna(expected_md5):
        expected_md5 = None

    rule(
        "PROV01",
        "provenance",
        (
            "UNKNOWN"
            if expected_md5 is None
            else "PASS"
            if md5.lower() == str(
                expected_md5
            ).lower()
            else "FAIL"
        ),
        md5,
        "MD5 matches original inventory",
    )

    expected_size = numeric(
        inventory.get("size_bytes")
    )

    rule(
        "PROV02",
        "provenance",
        (
            "UNKNOWN"
            if expected_size is None
            else "PASS"
            if expected_size == result["size_bytes"]
            else "FAIL"
        ),
        result["size_bytes"],
        f"Inventory size: {expected_size}",
    )

    # 2. Completeness of upstream records

    sources = {
        "metadata": metadata,
        "geometry": geometry,
        "processing": processing,
        "spatial": spatial,
        "signal": signal,
    }

    for name, record in sources.items():

        rule(
            f"JOIN_{name.upper()}",
            "integration",
            "PASS" if record else "UNKNOWN",
            bool(record),
            "Corresponding upstream record exists",
        )

    # 3. Independent raw signal inspection

    try:

        raw = inspect_raw_signal(path)

        result.update(raw)

        rule(
            "STR01",
            "structure",
            "PASS",
            raw["trace_count"],
            "Readable fixed-length Int16 trace layout",
        )

    except (OSError, ValueError, struct.error) as exc:

        raw = {}

        rule(
            "STR01",
            "structure",
            "FAIL",
            str(exc),
            "Readable fixed-length Int16 trace layout",
        )

    if raw:

        expected_traces = raw["trace_count"]

        for name, record in sources.items():

            count = numeric(
                record.get("trace_count")
            )

            rule(
                f"COUNT_{name.upper()}",
                "integration",
                (
                    "UNKNOWN"
                    if count is None
                    else "PASS"
                    if count == expected_traces
                    else "FAIL"
                ),
                count,
                f"Raw trace count: {expected_traces}",
            )

        sample_count = raw["samples_per_trace"]

        rule(
            "STR02",
            "structure",
            "PASS" if sample_count == 512 else "FAIL",
            sample_count,
            "Pilot configuration: 512 samples per trace",
        )

        trace_counts = raw["trace_sample_counts"]

        rule(
            "STR03",
            "structure",
            (
                "UNKNOWN"
                if trace_counts == [0]
                else "PASS"
                if trace_counts == [sample_count]
                else "WARNING"
                if set(trace_counts).issubset(
                    {0, sample_count}
                )
                else "FAIL"
            ),
            trace_counts,
            "Trace sample counts agree with binary header",
        )

        interval = raw["binary_interval_ps"]

        trace_intervals = raw[
            "trace_intervals_ps"
        ]

        known_intervals = [
            value for value in trace_intervals
            if value > 0
        ]

        interval_status = (
            "UNKNOWN"
            if not known_intervals
            else "PASS"
            if trace_intervals == [interval]
            else "WARNING"
        )

        result["interval_discrepancy_pct"] = (
            max(
                abs(value - interval)
                / interval * 100
                for value in known_intervals
            )
            if known_intervals
            else None
        )

        rule(
            "META01",
            "metadata",
            interval_status,
            trace_intervals,
            f"Binary interval: {interval} ps",
        )

        # 4. Signal quality

        constant = raw["constant_traces"]

        rule(
            "SIG01",
            "signal",
            (
                "FAIL"
                if constant == expected_traces
                else "WARNING"
                if constant > 0
                else "PASS"
            ),
            constant,
            "No constant-amplitude traces",
        )

        rule(
            "SIG02",
            "signal",
            (
                "WARNING"
                if raw["limit_samples"] > 0
                else "PASS"
            ),
            raw["limit_samples"],
            "Numerical-limit samples indicate potential saturation",
        )

        nonfinite = numeric(
            signal.get("nonfinite_samples")
        )

        rule(
            "SIG03",
            "signal",
            (
                "UNKNOWN"
                if nonfinite is None
                else "PASS"
                if nonfinite == 0
                else "FAIL"
            ),
            nonfinite,
            "No nonfinite samples in upstream audit",
        )

    # 5. Metadata and calibration

    unit_confirmed = parse_bool(
        metadata.get("picosecond_unit_confirmed")
    )

    rule(
        "META02",
        "metadata",
        (
            "PASS"
            if unit_confirmed is True
            else "UNKNOWN"
        ),
        unit_confirmed,
        "Vendor time unit explicitly documented",
    )

    epsilon = numeric(
        metadata.get("relative_permittivity")
    )

    rule(
        "META03",
        "metadata",
        (
            "UNKNOWN"
            if epsilon is None
            else "PASS"
            if epsilon >= 1
            else "FAIL"
        ),
        epsilon,
        "Physically plausible documented permittivity",
    )

    time_zero = parse_bool(
        metadata.get("time_zero_corrected")
    )

    rule(
        "DEP01",
        "depth",
        "PASS" if time_zero is True else "UNKNOWN",
        time_zero,
        "Time-zero correction verified",
    )

    rule(
        "DEP02",
        "depth",
        "UNKNOWN",
        "No independent velocity calibration record",
        "Propagation velocity independently calibrated",
    )

    rule(
        "DEP03",
        "depth",
        "UNKNOWN",
        "No verified antenna-height correction",
        "Antenna-height effect documented",
    )

    # 6. Relative and absolute spatial quality

    zero_pct = numeric(
        geometry.get("zero_step_pct")
    )

    result["zero_step_pct"] = zero_pct

    rule(
        "SPA01",
        "relative_geometry",
        (
            "UNKNOWN"
            if zero_pct is None
            else "WARNING"
            if zero_pct > 0
            else "PASS"
        ),
        zero_pct,
        "Repeated coordinates require interpretation",
    )

    line_created = parse_bool(
        geometry.get("line_created")
    )

    rule(
        "SPA02",
        "relative_geometry",
        (
            "UNKNOWN"
            if line_created is None
            else "PASS"
            if line_created
            else "FAIL"
        ),
        line_created,
        "Valid nondegenerate relative profile line",
    )

    for field, rule_id in [
        ("absolute_crs_verified", "SPA03"),
        ("metric_scale_verified", "SPA04"),
    ]:

        verified = parse_bool(
            geometry.get(field)
        )

        rule(
            rule_id,
            "absolute_geometry",
            (
                "PASS"
                if verified is True
                else "UNKNOWN"
            ),
            verified,
            f"{field} must be verified",
        )

    # 7. Fitness-for-purpose decisions

    dimensions = [
        "provenance",
        "integration",
        "structure",
        "signal",
        "metadata",
        "relative_geometry",
        "absolute_geometry",
        "depth",
    ]

    for dimension in dimensions:

        result[f"{dimension}_status"] = (
            aggregate_status(
                issue["status"]
                for issue in issues
                if issue["dimension"] == dimension
            )
        )

    purposes = {
        "signal_analysis": [
            "provenance",
            "structure",
            "signal",
            "integration",
        ],
        "time_domain_interpretation": [
            "provenance",
            "structure",
            "signal",
            "metadata",
            "integration",
        ],
        "relative_mapping": [
            "provenance",
            "integration",
            "relative_geometry",
        ],
        "quantitative_depth": [
            "provenance",
            "structure",
            "signal",
            "metadata",
            "depth",
            "integration",
        ],
        "absolute_mapping": [
            "provenance",
            "integration",
            "relative_geometry",
            "absolute_geometry",
        ],
    }

    for purpose, required in purposes.items():

        result[f"{purpose}_status"] = (
            aggregate_status(
                result[f"{dimension}_status"]
                for dimension in required
            )
        )

    result["warning_count"] = sum(
        issue["status"] == "WARNING"
        for issue in issues
    )

    result["failure_count"] = sum(
        issue["status"] == "FAIL"
        for issue in issues
    )

    result["unknown_count"] = sum(
        issue["status"] == "UNKNOWN"
        for issue in issues
    )

    return result, issues


def create_dashboard(profiles):

    columns = [
        "signal_analysis_status",
        "time_domain_interpretation_status",
        "relative_mapping_status",
        "quantitative_depth_status",
        "absolute_mapping_status",
    ]

    labels = [
        "Signal analysis",
        "Time-domain interpretation",
        "Relative mapping",
        "Quantitative depth",
        "Absolute mapping",
    ]

    colors = {
        "PASS": "#26835B",
        "WARNING": "#E6A23C",
        "FAIL": "#C94B50",
        "UNKNOWN": "#8793A1",
    }

    fig, ax = plt.subplots(
        figsize=(11, 5.5)
    )

    left = np.zeros(len(columns))

    for status in STATUSES:

        counts = np.array([
            profiles[column].eq(status).sum()
            for column in columns
        ])

        ax.barh(
            labels,
            counts,
            left=left,
            color=colors[status],
            label=status,
        )

        for index, count in enumerate(counts):

            if count:

                ax.text(
                    left[index] + count / 2,
                    index,
                    str(count),
                    ha="center",
                    va="center",
                    color="white",
                    fontweight="bold",
                )

        left += counts

    ax.set_xlabel("Number of GPR profiles")

    ax.set_title(
        "GPR Fieldwork QA/QC\n"
        "Fitness-for-purpose assessment"
    )

    ax.invert_yaxis()

    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.15),
        ncol=4,
        frameon=False,
    )

    fig.tight_layout()

    fig.savefig(
        FIGURES / "fieldwork_qa_dashboard.png",
        dpi=220,
        bbox_inches="tight",
    )

    plt.close(fig)


def main():

    for folder in [TABLES, REPORTS, FIGURES]:
        folder.mkdir(
            parents=True,
            exist_ok=True,
        )

    tables = {}

    for name, filename in REQUIRED_TABLES.items():

        keys = (
            ["relative_path"]
            if name in {"signal", "inventory"}
            else KEYS
        )

        tables[name] = load_table(
            filename, keys
        ).set_index(keys)

    files = sorted(
        path for path in RAW.rglob("*")
        if path.is_file()
        and path.suffix.lower() in {
            ".sgy", ".segy"
        }
    )

    if not files:
        raise RuntimeError("No SEG-Y files found")

    identities = [
        (path.parent.parent.name, path.stem)
        for path in files
    ]

    if len(set(identities)) != len(identities):
        raise ValueError(
            "Duplicate raw profile identities"
        )

    profile_records = []
    issue_records = []

    print("\nAUTOMATED FIELDWORK QA/QC")
    print("=" * 80)

    for path in files:

        profile, issues = assess_profile(
            path, tables
        )

        profile_records.append(profile)
        issue_records.extend(issues)

        print(
            f"{profile['location_id']}_"
            f"{profile['profile_id']}: "
            f"warnings={profile['warning_count']} | "
            f"failures={profile['failure_count']} | "
            f"unknown={profile['unknown_count']}"
        )

    profiles = pd.DataFrame(profile_records)
    rules = pd.DataFrame(issue_records)

    issues = rules[
        rules["status"] != "PASS"
    ].copy()

    profiles.to_csv(
        TABLES / "fieldwork_qa_profile_results.csv",
        index=False,
    )

    rules.to_csv(
        TABLES / "fieldwork_qa_all_checks.csv",
        index=False,
    )

    issues.to_csv(
        TABLES / "fieldwork_qa_issue_register.csv",
        index=False,
    )

    activity = profiles.groupby(
        "location_id"
    ).agg(
        profiles=("profile_id", "count"),
        warnings=("warning_count", "sum"),
        failures=("failure_count", "sum"),
        unknown_checks=("unknown_count", "sum"),
    ).reset_index()

    activity.to_csv(
        TABLES / "fieldwork_qa_activity_summary.csv",
        index=False,
    )

    status_columns = [
        column for column in profiles.columns
        if column.endswith("_status")
    ]

    summary = {
        "rule_version": RULE_VERSION,
        "profiles": len(profiles),
        "survey_activities": int(
            profiles["location_id"].nunique()
        ),
        "total_checks": len(rules),
        "check_status_counts": {
            status: int(
                rules["status"].eq(status).sum()
            )
            for status in STATUSES
        },
        "profile_status_counts": {
            column: {
                status: int(
                    profiles[column].eq(status).sum()
                )
                for status in STATUSES
            }
            for column in status_columns
        },
        "limitations": [
            "Pilot-specific SEG-Y format",
            "Research QA rules, not certified standards",
            "Potential saturation is not confirmed clipping",
            "Repeated coordinates do not prove stationary acquisition",
            "Checks do not establish utility detection accuracy",
            "Unknown calibration is not evidence of conformity",
        ],
    }

    for column in [
        "trace_count",
        "constant_traces",
        "all_zero_traces",
        "limit_samples",
    ]:

        if column in profiles:

            summary[f"total_{column}"] = int(
                profiles[column].sum()
            )

    (REPORTS / "fieldwork_qa_summary.json").write_text(
        json.dumps(
            summary,
            indent=4,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    create_dashboard(profiles)

    print("\nQA/QC SUMMARY")
    print("=" * 80)
    print(json.dumps(summary, indent=4))

    print("\nFIELDWORK QA/QC COMPLETED")


if __name__ == "__main__":
    main()
