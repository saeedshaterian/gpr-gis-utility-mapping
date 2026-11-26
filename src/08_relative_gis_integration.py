from pathlib import Path
import json

import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt

from shapely.geometry import LineString


ROOT = Path(__file__).resolve().parents[1]

SPATIAL = ROOT / "data" / "processed" / "spatial"
STANDARD = ROOT / "data" / "processed" / "standardized"

GIS = ROOT / "gis"
TABLES = ROOT / "outputs" / "tables"
REPORTS = ROOT / "outputs" / "reports"
FIGURES = ROOT / "outputs" / "figures" / "gis"

for folder in [GIS, TABLES, REPORTS, FIGURES]:
    folder.mkdir(parents=True, exist_ok=True)


INPUT = SPATIAL / "all_trace_coordinates.csv"

MARKS = STANDARD / "all_trace_marks.csv"

OUTPUT = GIS / "gpr_relative_survey.gpkg"

TEMP_OUTPUT = GIS / "gpr_relative_survey_build.gpkg"


df = pd.read_csv(
    INPUT,
    dtype={
        "location_id": str,
        "profile_id": str,
    },
)

marks = pd.read_csv(
    MARKS,
    dtype={
        "location_id": str,
        "profile_id": str,
    },
)

KEYS = [
    "location_id",
    "profile_id",
    "trace_index",
]


if df.duplicated(KEYS).any():
    raise ValueError("Duplicate trace identifiers.")

if marks.duplicated(KEYS).any():
    raise ValueError("Duplicate mark identifiers.")


df = df.merge(
    marks[
        KEYS + [
            "raw_mark_value",
            "valid_positive_mark",
        ]
    ],
    on=KEYS,
    how="left",
    validate="one_to_one",
    indicator=True,
)

if not df["_merge"].eq("both").all():
    raise ValueError("Unmatched trace metadata.")

df = df.drop(columns="_merge")


if not np.isfinite(
    df[
        ["source_x_scaled", "source_y_scaled"]
    ].to_numpy()
).all():

    raise ValueError("Nonfinite source coordinates.")


point_frames = []
line_records = []
quality_records = []
location_records = []


print("\nRELATIVE GPR-GIS INTEGRATION")
print("=" * 75)


for location, site in df.groupby(
    "location_id",
    sort=True,
):

    site = site.sort_values(
        ["profile_id", "trace_index"]
    ).copy()

    origin_x = float(
        site["source_x_scaled"].iloc[0]
    )

    origin_y = float(
        site["source_y_scaled"].iloc[0]
    )

    site["local_x_native"] = (
        site["source_x_scaled"] - origin_x
    )

    site["local_y_native"] = (
        site["source_y_scaled"] - origin_y
    )

    site["local_origin_x"] = origin_x
    site["local_origin_y"] = origin_y

    site["absolute_crs_verified"] = False

    site["coordinate_status"] = (
        "Relative native coordinates; "
        "metric scale unverified"
    )

    site_ratios = []

    print(f"\nLOCATION: {location}")

    fig, ax = plt.subplots(
        figsize=(10, 9)
    )

    for profile, group in site.groupby(
        "profile_id",
        sort=True,
    ):

        group = group.sort_values(
            "trace_index"
        ).copy()

        x = group["local_x_native"].to_numpy()
        y = group["local_y_native"].to_numpy()

        coordinates = np.column_stack([x, y])

        steps = np.hypot(
            np.diff(x),
            np.diff(y),
        )

        native_length = float(
            steps.sum()
        )

        nominal_length = float(
            group["nominal_distance_m"].max()
            - group["nominal_distance_m"].min()
        )

        unique_positions = len(
            np.unique(
                coordinates,
                axis=0,
            )
        )

        zero_steps = int(
            np.count_nonzero(steps == 0)
        )

        zero_step_pct = (
            100.0 * zero_steps / len(steps)
            if len(steps)
            else 0.0
        )

        ratio = (
            nominal_length / native_length
            if native_length > 0
            else np.nan
        )

        if np.isfinite(ratio):
            site_ratios.append(ratio)

        group["local_distance_native"] = np.r_[
            0.0,
            np.cumsum(steps),
        ]

        group["zero_coordinate_step"] = np.r_[
            False,
            steps == 0,
        ]

        group["geometry_source"] = (
            "SEG-Y source XY"
        )

        group["metric_scale_verified"] = False

        point_frames.append(group)

        line_created = False

        if unique_positions >= 2:

            geometry = LineString(
                coordinates
            )

            if geometry.is_valid and geometry.length > 0:

                line_records.append({
                    "location_id": location,
                    "profile_id": profile,
                    "trace_count": len(group),
                    "nominal_length_m": nominal_length,
                    "native_length": native_length,
                    "unique_positions": unique_positions,
                    "zero_step_pct": zero_step_pct,
                    "absolute_crs_verified": False,
                    "metric_scale_verified": False,
                    "geometry": geometry,
                })

                line_created = True

        quality_records.append({
            "location_id": location,
            "profile_id": profile,
            "trace_count": len(group),
            "unique_positions": unique_positions,
            "zero_step_count": zero_steps,
            "zero_step_pct": zero_step_pct,
            "nominal_length_m": nominal_length,
            "native_length": native_length,
            "nominal_to_native_ratio": ratio,
            "line_created": line_created,
            "absolute_crs_verified": False,
            "metric_scale_verified": False,
        })

        ax.plot(
            x,
            y,
            linewidth=1.3,
            label=profile,
        )

        ax.scatter(
            x[0],
            y[0],
            marker="o",
            s=25,
        )

        ax.scatter(
            x[-1],
            y[-1],
            marker="x",
            s=35,
        )

        print(
            f"{profile}: "
            f"{len(group)} traces | "
            f"{unique_positions} unique positions | "
            f"zero steps={zero_step_pct:.2f}% | "
            f"line={line_created}"
        )

    ratios = np.asarray(
        site_ratios,
        dtype=float,
    )

    median_ratio = (
        float(np.median(ratios))
        if ratios.size
        else None
    )

    location_records.append({
        "location_id": location,
        "trace_count": len(site),
        "profile_count": int(
            site["profile_id"].nunique()
        ),
        "origin_x_native": origin_x,
        "origin_y_native": origin_y,
        "median_nominal_to_native_ratio": median_ratio,
        "absolute_crs_verified": False,
        "metric_scale_verified": False,
    })

    ax.set_title(
        f"Survey {location}\n"
        "Relative source-coordinate geometry"
    )

    ax.set_xlabel(
        "Local X (unverified native units)"
    )

    ax.set_ylabel(
        "Local Y (unverified native units)"
    )

    ax.set_aspect(
        "equal",
        adjustable="datalim",
    )

    ax.grid(alpha=0.25)

    ax.legend(
        loc="best",
        fontsize=8,
    )

    ax.ticklabel_format(
        style="plain",
        useOffset=False,
    )

    fig.tight_layout()

    fig.savefig(
        FIGURES / f"{location}_relative_survey.png",
        dpi=200,
        bbox_inches="tight",
    )

    plt.close(fig)


combined = pd.concat(
    point_frames,
    ignore_index=True,
)

quality = pd.DataFrame(
    quality_records
)

locations = pd.DataFrame(
    location_records
)


if len(combined) != len(df):
    raise ValueError(
        "Trace count changed during GIS processing."
    )


quality.to_csv(
    TABLES / "gis_geometry_quality.csv",
    index=False,
)

locations.to_csv(
    TABLES / "gis_location_summary.csv",
    index=False,
)


combined.to_csv(
    SPATIAL / "relative_trace_coordinates.csv",
    index=False,
)


points = gpd.GeoDataFrame(
    combined,
    geometry=gpd.points_from_xy(
        combined["local_x_native"],
        combined["local_y_native"],
    ),
    crs=None,
)


if not line_records:
    raise RuntimeError(
        "No valid profile geometries."
    )


lines = gpd.GeoDataFrame(
    line_records,
    geometry="geometry",
    crs=None,
)


if TEMP_OUTPUT.exists():
    TEMP_OUTPUT.unlink()


# Separate survey locations into independent layers.
# Their local origins are not geographically comparable.

layer_records = []

for location in locations["location_id"]:

    safe_id = location.replace(".", "_")

    site_points = points[
        points["location_id"] == location
    ].copy()

    site_lines = lines[
        lines["location_id"] == location
    ].copy()

    point_layer = f"traces_{safe_id}"
    line_layer = f"profiles_{safe_id}"

    site_points.to_file(
        TEMP_OUTPUT,
        layer=point_layer,
        driver="GPKG",
        engine="pyogrio",
        index=False,
    )

    layer_records.append({
        "layer": point_layer,
        "expected_count": len(site_points),
    })

    if not site_lines.empty:

        site_lines.to_file(
            TEMP_OUTPUT,
            layer=line_layer,
            driver="GPKG",
            engine="pyogrio",
            index=False,
        )

        layer_records.append({
            "layer": line_layer,
            "expected_count": len(site_lines),
        })


# Read-back validation of every exported layer.

for record in layer_records:

    check = gpd.read_file(
        TEMP_OUTPUT,
        layer=record["layer"],
        engine="pyogrio",
    )

    if len(check) != record["expected_count"]:
        raise RuntimeError(
            f"Feature count mismatch: {record['layer']}"
        )

    if check.geometry.is_empty.any():
        raise RuntimeError(
            f"Empty geometry: {record['layer']}"
        )

    if not check.geometry.is_valid.all():
        raise RuntimeError(
            f"Invalid geometry: {record['layer']}"
        )

    record["readback_count"] = len(check)
    record["readback_validated"] = True

    print(
        f"Validated layer: "
        f"{record['layer']} | "
        f"{len(check)} features"
    )


TEMP_OUTPUT.replace(OUTPUT)


summary = {
    "locations": int(
        combined["location_id"].nunique()
    ),
    "trace_points": len(points),
    "profile_lines": len(lines),
    "profiles_without_valid_line": int(
        (~quality["line_created"]).sum()
    ),
    "total_zero_steps": int(
        quality["zero_step_count"].sum()
    ),
    "total_nominal_length_m": float(
        quality["nominal_length_m"].sum()
    ),
    "absolute_crs_verified": False,
    "metric_scale_verified": False,
    "empirical_scaling_applied": False,
    "geometry_status": "Exploratory relative geometry",
    "coordinate_units": "Unverified native units",
    "independent_local_origin_per_location": True,
    "layers": layer_records,
    "geopackage": OUTPUT.relative_to(ROOT).as_posix(),
}


(REPORTS / "gis_integration_summary.json").write_text(
    json.dumps(
        summary,
        indent=4,
        allow_nan=False,
    ),
    encoding="utf-8",
)


print("\nGIS INTEGRATION SUMMARY")
print("=" * 75)

print(json.dumps(summary, indent=4))

print("\nGIS INTEGRATION COMPLETED")
print(f"GeoPackage: {OUTPUT}")
print(f"Figures: {FIGURES}")