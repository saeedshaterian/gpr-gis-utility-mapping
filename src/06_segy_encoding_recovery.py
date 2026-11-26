from pathlib import Path
import json
import re

import numpy as np
import pandas as pd
import segyio


ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw"
REPORTS = ROOT / "outputs" / "reports"
TABLES = ROOT / "outputs" / "tables"

DECODED = REPORTS / "decoded_headers"

for folder in [REPORTS, TABLES, DECODED]:
    folder.mkdir(parents=True, exist_ok=True)


ENCODINGS = [
    "ascii",
    "utf-8",
    "latin-1",
    "cp037",
    "cp500",
]

files = sorted(
    p for p in RAW.rglob("*")
    if p.is_file()
    and p.suffix.lower() in {".sgy", ".segy"}
)

records = []
coordinate_records = []

print("\nSEG-Y ENCODING RECOVERY")
print("=" * 75)


def decode_score(text):

    printable = sum(
        c.isprintable() or c in "\r\n\t"
        for c in text
    )

    printable_ratio = printable / max(len(text), 1)

    keywords = [
        "GPR",
        "RADAR",
        "GPS",
        "GNSS",
        "COORDINATE",
        "SAMPLE",
        "TRACE",
        "FREQUENCY",
        "SURVEY",
        "LATITUDE",
        "LONGITUDE",
        "SEG",
        "TIME",
        "MALÅ",
        "MALA",
    ]

    upper = text.upper()

    hits = [
        word for word in keywords
        if word in upper
    ]

    return printable_ratio, hits


def signed_int(data, offset, size, endian):

    return int.from_bytes(
        data[offset:offset + size],
        byteorder=endian,
        signed=True,
    )


for index, path in enumerate(files, start=1):

    location_id = path.parent.parent.name
    profile_id = path.stem

    profile = f"{location_id}_{profile_id}"

    print(f"\n[{index}/{len(files)}] {profile}")

    with path.open("rb") as stream:

        textual = stream.read(3200)
        binary = stream.read(400)

    # Preserve the original header bytes.

    (DECODED / f"{profile}_textual.bin").write_bytes(
        textual
    )

    (DECODED / f"{profile}_binary.bin").write_bytes(
        binary
    )

    for encoding in ENCODINGS:

        decoded = textual.decode(
            encoding,
            errors="replace",
        )

        ratio, hits = decode_score(decoded)

        lines = [
            decoded[i:i + 80]
            for i in range(0, len(decoded), 80)
        ]

        output = "\n".join(lines)

        output = re.sub(
            r"[\x00-\x08\x0b\x0c\x0e-\x1f]",
            ".",
            output,
        )

        (DECODED / f"{profile}_{encoding}.txt").write_text(
            output,
            encoding="utf-8",
        )

        records.append({
            "profile": profile,
            "encoding": encoding,
            "printable_ratio": ratio,
            "keyword_count": len(hits),
            "keywords": "; ".join(hits),
        })

        if hits:

            print(
                f"{encoding}: "
                f"keywords = {hits}"
            )

    # Compare binary header byte orders.

    for endian in ["little", "big"]:

        interval = signed_int(
            binary, 16, 2, endian
        )

        samples = signed_int(
            binary, 20, 2, endian
        )

        format_code = signed_int(
            binary, 24, 2, endian
        )

        print(
            f"{endian}: "
            f"interval={interval}, "
            f"samples={samples}, "
            f"format={format_code}"
        )

    # Inspect coordinate fields without assigning a CRS.

    with segyio.open(
        str(path),
        mode="r",
        ignore_geometry=True,
        strict=False,
        endian="little",
    ) as f:

        raw_x = np.asarray(
            f.attributes(73)[:],
            dtype=np.int64,
        )

        raw_y = np.asarray(
            f.attributes(77)[:],
            dtype=np.int64,
        )

        scalar = np.asarray(
            f.attributes(71)[:],
            dtype=np.float64,
        )

        factor = np.ones_like(scalar)

        factor[scalar > 0] = scalar[scalar > 0]

        factor[scalar < 0] = (
            1.0 / np.abs(scalar[scalar < 0])
        )

        scaled_x = raw_x * factor
        scaled_y = raw_y * factor

        for i in range(len(raw_x)):

            coordinate_records.append({
                "profile": profile,
                "trace_index": i,
                "source_x_raw": int(raw_x[i]),
                "source_y_raw": int(raw_y[i]),
                "coordinate_scalar": scalar[i],
                "source_x_scaled": scaled_x[i],
                "source_y_scaled": scaled_y[i],
                "x_hex": (
                    f"{int(raw_x[i]) & 0xffffffff:08X}"
                ),
                "y_hex": (
                    f"{int(raw_y[i]) & 0xffffffff:08X}"
                ),
            })


encoding_df = pd.DataFrame(records)

encoding_df.to_csv(
    TABLES / "textual_encoding_candidates.csv",
    index=False,
)

coordinate_df = pd.DataFrame(coordinate_records)

coordinate_df.to_csv(
    TABLES / "coordinate_raw_encoding.csv",
    index=False,
)


ranking = (
    encoding_df
    .groupby("encoding")
    .agg(
        mean_printable_ratio=(
            "printable_ratio", "mean"
        ),
        total_keyword_hits=(
            "keyword_count", "sum"
        ),
    )
    .reset_index()
    .sort_values(
        ["total_keyword_hits", "mean_printable_ratio"],
        ascending=False,
    )
)

ranking.to_csv(
    TABLES / "encoding_candidate_ranking.csv",
    index=False,
)


summary = {
    "profiles_analyzed": len(files),
    "coordinate_records": len(coordinate_df),
    "encodings_tested": ENCODINGS,
    "textual_header_encoding_verified": False,
    "absolute_crs_verified": False,
    "encoding_ranking": ranking.to_dict(
        orient="records"
    ),
}

(REPORTS / "encoding_recovery_summary.json").write_text(
    json.dumps(summary, indent=4),
    encoding="utf-8",
)


print("\nENCODING CANDIDATE RANKING")
print("=" * 75)

print(ranking.to_string(index=False))

print("\nRECOVERY SUMMARY")
print("=" * 75)

print(json.dumps(summary, indent=4))

print("\nENCODING DIAGNOSTICS COMPLETED")