
from pathlib import Path
import json

import numpy as np
import pandas as pd
import geopandas as gpd
import pyogrio

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from matplotlib.lines import Line2D


ROOT = Path(__file__).resolve().parents[1]

GIS = ROOT / "gis"
TABLES = ROOT / "outputs" / "tables"
REPORTS = ROOT / "outputs" / "reports"
FIGURES = ROOT / "outputs" / "figures" / "quality"

SOURCE = GIS / "gpr_relative_survey.gpkg"

OUTPUT = GIS / "gpr_quality_aware_survey.gpkg"

TEMP = GIS / "gpr_quality_aware_build.gpkg"

QA_FILE = TABLES / "fieldwork_qa_profile_results.csv"

KEYS = ["location_id", "profile_id"]

STATUS_FIELDS = [
    "provenance_status",
    "integration_status",
    "structure_status",
    "signal_status",
    "metadata_status",
    "relative_geometry_status",
    "absolute_geometry_status",
    "depth_status",
    "signal_analysis_status",
    "time_domain_interpretation_status",
    "relative_mapping_status",
    "quantitative_depth_status",
    "absolute_mapping_status",
]

COUNT_FIELDS = [
    "warning_count",
    "failure_count",
    "unknown_count",
]

METRIC_FIELDS = [
    "constant_traces",
    "all_zero_traces",
    "limit_samples",
    "limit_samples_pct",
    "interval_discrepancy_pct",
]

ALLOWED = {
    "PASS",
    "WARNING",
    "FAIL",
    "UNKNOWN",
}

COLORS = {
    "PASS": "#26835B",
    "WARNING": "#E6A23C",
    "FAIL": "#C94B50",
    "UNKNOWN": "#8793A1",
}


def load_qa():

    qa = pd.read_csv(
        QA_FILE,
        dtype={key: str for key in KEYS},
    )

    required = (
        KEYS
        + STATUS_FIELDS
        + COUNT_FIELDS
        + METRIC_FIELDS
    )

    missing = set(required) - set(qa.columns)

    if missing:
        raise ValueError(
            f"Missing QA fields: {missing}"
        )

    if qa[KEYS].isna().any().any():
        raise ValueError(
            "Missing QA identifiers"
        )

    if qa.duplicated(KEYS).any():
        raise ValueError(
            "Duplicate QA profile identifiers"
        )

    for field in STATUS_FIELDS:

        if not qa[field].isin(ALLOWED).all():
            raise ValueError(
                f"Invalid QA status: {field}"
            )

    return qa[required].copy()


def attach_quality(features, qa):

    if features[KEYS].isna().any().any():
        raise ValueError(
            "Missing GIS profile identifiers"
        )

    features = features.copy()

    for key in KEYS:
        features[key] = features[key].astype(str)

    collisions = (
        set(features.columns)
        & set(qa.columns)
    ) - set(KEYS)

    if collisions:
        raise ValueError(
            f"Unexpected field collisions: {collisions}"
        )

    original_count = len(features)

    merged = features.merge(
        qa,
        on=KEYS,
        how="left",
        validate="many_to_one",
        indicator=True,
    )

    if not merged["_merge"].eq("both").all():

        missing = merged.loc[
            merged["_merge"] != "both",
            KEYS,
        ].drop_duplicates()

        raise ValueError(
            f"Unmatched GIS profiles:\n{missing}"
        )

    merged = merged.drop(columns="_merge")

    if len(merged) != original_count:
        raise ValueError(
            "Feature count changed during QA join"
        )

    merged["qa_scope"] = "Profile-level assessment"

    merged["absolute_mapping_approved"] = (
        merged["absolute_mapping_status"] == "PASS"
    )

    merged["quantitative_depth_approved"] = (
        merged["quantitative_depth_status"] == "PASS"
    )

    merged["utility_confirmation_status"] = (
        "Not established by QA/QC"
    )

    return gpd.GeoDataFrame(
        merged,
        geometry=features.geometry.name,
        crs=features.crs,
    )


def validate_export(original, exported):

    if len(original) != len(exported):
        raise ValueError(
            "Read-back feature count mismatch"
        )

    if exported.geometry.is_empty.any():
        raise ValueError(
            "Empty exported geometry"
        )

    if exported.geometry.isna().any():
        raise ValueError(
            "Missing exported geometry"
        )

    if not exported.geometry.is_valid.all():
        raise ValueError(
            "Invalid exported geometry"
        )

    if original.crs != exported.crs:
        raise ValueError(
            "Unexpected CRS modification"
        )

    identity = KEYS.copy()

    if "trace_index" in original.columns:
        identity.append("trace_index")

    for frame in [original, exported]:

        if frame.duplicated(identity).any():
            raise ValueError(
                "Duplicate feature identifiers"
            )

    left = original.set_index(identity).sort_index()
    right = exported.set_index(identity).sort_index()

    if not left.index.equals(right.index):
        raise ValueError(
            "Exported identifiers changed"
        )

    for field in STATUS_FIELDS:

        if not left[field].equals(right[field]):
            raise ValueError(
                f"QA status changed: {field}"
            )

    same_geometry = left.geometry.geom_equals_exact(
        right.geometry,
        tolerance=0.0,
    )

    if not same_geometry.all():
        raise ValueError(
            "Geometry changed during export"
        )


def create_quality_map(lines, location):

    fields = [
        "signal_analysis_status",
        "relative_mapping_status",
        "absolute_mapping_status",
        "quantitative_depth_status",
    ]

    titles = [
        "Signal analysis",
        "Relative mapping",
        "Absolute mapping",
        "Quantitative depth",
    ]

    fig, axes = plt.subplots(
        2, 2,
        figsize=(12, 10),
    )

    for ax, field, title in zip(
        axes.flat,
        fields,
        titles,
    ):

        for status, color in COLORS.items():

            subset = lines[
                lines[field] == status
            ]

            if not subset.empty:

                subset.plot(
                    ax=ax,
                    color=color,
                    linewidth=2.5,
                )

        ax.set_title(title)

        ax.set_xlabel(
            "Local X (native units)"
        )

        ax.set_ylabel(
            "Local Y (native units)"
        )

        ax.set_aspect(
            "equal",
            adjustable="datalim",
        )

        ax.grid(alpha=0.2)

        ax.ticklabel_format(
            style="plain",
            useOffset=False,
        )

    handles = [
        Line2D(
            [0], [0],
            color=color,
            lw=3,
            label=status,
        )
        for status, color in COLORS.items()
    ]

    fig.legend(
        handles=handles,
        loc="lower center",
        ncol=4,
        frameon=False,
    )

    fig.suptitle(
        f"Survey {location}: Quality-aware GIS\n"
        "Relative geometry only; "
        "absolute CRS and metric scale unverified",
        fontsize=13,
    )

    fig.tight_layout(
        rect=[0, 0.05, 1, 0.93]
    )

    filename = (
        f"{location}_quality_aware_map.png"
    )

    fig.savefig(
        FIGURES / filename,
        dpi=220,
        bbox_inches="tight",
    )

    plt.close(fig)


def main():

    for folder in [
        GIS, TABLES, REPORTS, FIGURES
    ]:

        folder.mkdir(
            parents=True,
            exist_ok=True,
        )

    if not SOURCE.exists():
        raise FileNotFoundError(SOURCE)

    qa = load_qa()

    if TEMP.exists():
        TEMP.unlink()

    layers = pyogrio.list_layers(SOURCE)

    records = []
    seen_profiles = set()

    print("\nQUALITY-AWARE GIS INTEGRATION")
    print("=" * 80)

    for layer_name, geometry_type in layers:

        if not layer_name.startswith(
            ("traces_", "profiles_")
        ):
            continue

        source = gpd.read_file(
            SOURCE,
            layer=layer_name,
            engine="pyogrio",
        )

        if source.empty:
            raise ValueError(
                f"Empty source layer: {layer_name}"
            )

        merged = attach_quality(
            source, qa
        )

        output_layer = f"qa_{layer_name}"

        merged.to_file(
            TEMP,
            layer=output_layer,
            driver="GPKG",
            engine="pyogrio",
            index=False,
        )

        exported = gpd.read_file(
            TEMP,
            layer=output_layer,
            engine="pyogrio",
        )

        validate_export(
            merged, exported
        )

        feature_type = (
            "trace"
            if layer_name.startswith("traces_")
            else "profile"
        )

        if feature_type == "profile":

            seen_profiles.update(
                merged[KEYS].itertuples(
                    index=False,
                    name=None,
                )
            )

            for location, group in merged.groupby(
                "location_id"
            ):

                create_quality_map(
                    group, location
                )

        records.append({
            "source_layer": layer_name,
            "output_layer": output_layer,
            "feature_type": feature_type,
            "feature_count": len(exported),
            "geometry_type": str(geometry_type),
            "qa_join_validated": True,
            "geometry_preserved": True,
            "crs_preserved": True,
        })

        print(
            f"{output_layer}: "
            f"{len(exported)} features | "
            "QA join and read-back validated"
        )

    expected_profiles = set(
        qa[KEYS].itertuples(
            index=False,
            name=None,
        )
    )

    if seen_profiles != expected_profiles:

        raise ValueError(
            "Profile coverage mismatch. "
            f"Missing: {expected_profiles - seen_profiles}; "
            f"Unexpected: {seen_profiles - expected_profiles}"
        )

    if not records:
        raise RuntimeError(
            "No GIS layers exported"
        )

    TEMP.replace(OUTPUT)

    layer_table = pd.DataFrame(records)

    layer_table.to_csv(
        TABLES / "quality_aware_gis_layers.csv",
        index=False,
    )

    summary = {
        "profiles": len(qa),
        "survey_activities": int(
            qa["location_id"].nunique()
        ),
        "gis_layers": len(records),
        "trace_features": sum(
            row["feature_count"]
            for row in records
            if row["feature_type"] == "trace"
        ),
        "profile_features": sum(
            row["feature_count"]
            for row in records
            if row["feature_type"] == "profile"
        ),
        "profile_coverage_validated": True,
        "absolute_mapping_pass_profiles": int(
            qa["absolute_mapping_status"]
            .eq("PASS").sum()
        ),
        "quantitative_depth_pass_profiles": int(
            qa["quantitative_depth_status"]
            .eq("PASS").sum()
        ),
        "original_geopackage_preserved": True,
        "qa_scope": "Profile-level assessment",
        "utility_confirmation": (
            "Not established by QA/QC"
        ),
        "output": OUTPUT.relative_to(
            ROOT
        ).as_posix(),
        "layers": records,
    }

    (REPORTS / "quality_aware_gis_summary.json").write_text(
        json.dumps(
            summary,
            indent=4,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    print("\nQUALITY-AWARE GIS SUMMARY")
    print("=" * 80)

    print(json.dumps(
        summary,
        indent=4,
    ))

    print("\nQUALITY-AWARE GIS COMPLETED")


if __name__ == "__main__":
    main()
