# GPR–GIS Integration and Fieldwork Standardization for Underground Utility Mapping

**Independent Engineering Research Project**

**Author:** Saeed Shaterian Bidgoli

**Status:** Research prototype | Synthetic benchmark completed | 13 unit tests passed

## 1. Project Overview

This project develops a reproducible engineering workflow for ground-penetrating radar (GPR) signal processing, spatial data integration, metadata standardization, quality control and physics-based interpretation of underground utility survey data.

The research combines real-world GPR observations with analytical synthetic experiments to investigate the challenges associated with reliable underground utility mapping and standardized fieldwork data management.

## 2. Research Objectives

- Develop a reproducible GPR data processing pipeline.
- Investigate vendor-specific SEG-Y encoding and metadata conventions.
- Identify spatial data quality and coordinate referencing limitations.
- Integrate GPR acquisition records into GIS-compatible data structures.
- Detect potential subsurface reflection candidates.
- Assess reflection candidates using physics-based hyperbola models.
- Quantify model performance through controlled synthetic experiments.
- Propose a standardized fieldwork and data management protocol.

## 3. Dataset and Provenance

The project uses publicly accessible research data available through 4TU.ResearchData.

**Dataset DOI:**  
https://doi.org/10.4121/96303227-5886-41c9-8607-70fdd2cfe7c1

**Associated research publication:**  
https://pmc.ncbi.nlm.nih.gov/articles/PMC10973596/

The metadata inventory covers 125 survey activities across 13 projects.

Project 07 was selected as the initial pilot dataset.

| Dataset characteristic | Value |
|---|---:|
| Pilot survey activities | 4 |
| GPR profiles | 29 |
| Total traces | 5,491 |
| Samples per trace | 512 |
| Total amplitude samples | 2,811,392 |
| Nominal trace spacing | 0.02 m |
| Antenna frequency | 500 MHz |
| Nominal recording window | 50 ns |
| Decoded sampling interval | 0.098 ns |
| Relative dielectric permittivity | 9.0 |
| Total nominal profile length | 109.24 m |

Original datasets are not redistributed in this repository. Users should obtain them directly from the original data provider and comply with the applicable dataset licence.

## 4. Research Workflow

```mermaid
flowchart TD
    A[Raw SEG-Y and survey metadata] --> B[Dataset inventory and quality audit]
    B --> C[Binary header and encoding analysis]
    C --> D[GPR signal processing]
    C --> E[Spatial coordinate extraction]
    E --> F[Coordinate diagnostics]
    C --> G[RadarMap metadata standardization]
    F --> H[Relative GIS integration]
    G --> H
    D --> I[Reflection candidate detection]
    G --> I
    I --> J[Physics-based hyperbola assessment]
    J --> K[Depth sensitivity analysis]
    J --> L[Synthetic benchmark]
    H --> M[Fieldwork standardization protocol]
    K --> M
    L --> M
```

## 5. SEG-Y Decoding and Metadata Standardization

The pilot dataset contains vendor-specific SEG-Y conventions associated with RadarMap software.

The workflow investigates:

- Little-endian binary encoding.
- Signed 16-bit amplitude representation.
- Textual and binary header interpretation.
- Picosecond-based temporal sampling conventions.
- Coordinate scaling and encoding.
- Relative dielectric permittivity.
- Field marker indicators.

All 29 pilot radargrams were successfully decoded, with no nonfinite amplitude samples.

## 6. GPR Signal Processing

The exploratory processing pipeline incorporates:

- DC-offset removal.
- Dewow filtering.
- Background subtraction.
- Controlled time-dependent gain.
- Radargram visualization.
- Signal quality diagnostics.

A total of 349 amplitude samples were identified at the numerical representation limits, corresponding to approximately 0.0124% of the recorded samples.

These samples are treated as potential saturation indicators rather than confirmed clipping.

## 7. Spatial Data Quality and GIS Integration

The spatial workflow extracts trace-level coordinates and constructs exploratory relative survey geometries.

The GIS output contains eight layers representing trace positions and acquisition profiles across four survey activities.

| Spatial quality indicator | Result |
|---|---:|
| Trace points | 5,491 |
| Profile lines | 29 |
| GIS layers | 8 |
| Layers passing feature-count readback checks | 8 |
| Consecutive zero-coordinate steps | 3,466 |

The absolute coordinate reference system and metric scale remain unverified.

Consequently, the GIS outputs are classified as exploratory relative geometries and must not be used as authoritative utility location maps.

## 8. Reflection Candidate Detection

An exploratory signal-based algorithm identified 129 reflection candidates across 28 of the 29 radargrams.

The detection workflow uses signal-envelope information, robust amplitude scoring and spatial-temporal separation criteria.

Reflection candidates are not equivalent to confirmed underground utilities.

## 9. Physics-Based Hyperbola Assessment

The assessment algorithm evaluates candidate reflections using an analytical point-diffractor travel-time model:

```text
t(x) = sqrt(t0² + 4(x - x0)² / v²)
```

where:

- x is the nominal along-track position.
- x0 is the estimated hyperbola apex position.
- t0 is the estimated apex travel time.
- v is the apparent electromagnetic propagation velocity.

The model compares hyperbolic and horizontal reflection responses and evaluates bilateral wing support.

| Assessment outcome | Candidates |
|---|---:|
| Exploratory hyperbola support | 3 |
| Insufficient hyperbola support | 80 |
| Insufficient spatial coverage | 46 |
| Total | 129 |

The project also generated 996 depth sensitivity records using alternative dielectric permittivity and time-zero scenarios.

No field utilities have been independently confirmed.

## 10. Synthetic Benchmark

The physics-based assessment algorithm was evaluated using 576 analytical synthetic experiments.

The experimental design includes:

- Four reflection scenarios.
- Four target-depth settings.
- Four dielectric permittivity settings.
- Three noise levels.
- Three random seeds.

The scenarios include isolated hyperbolic reflections, mixed reflections, horizontal reflectors and noise-only signals.

### Classification Results

| Metric | Result |
|---|---:|
| Total experiments | 576 |
| Positive cases | 288 |
| Negative cases | 288 |
| True positives | 270 |
| True negatives | 288 |
| False positives | 0 |
| False negatives | 18 |
| Sensitivity | 93.75% |
| Specificity | 100% |
| Precision | 100% |
| Accuracy | 96.875% |

### Physical Parameter Estimation

Errors were calculated for the 270 accepted positive synthetic cases.

| Parameter | MAE | RMSE |
|---|---:|---:|
| Apparent depth | 0.0412 m | 0.0584 m |
| Apex position | 0.0450 m | 0.0700 m |
| Propagation velocity | 0.00358 m/ns | 0.00511 m/ns |
| Apex travel time | 0.342 ns | 0.476 ns |

These results describe candidate-conditioned synthetic model assessment. They do not establish end-to-end detection accuracy or field utility identification performance.

### Synthetic Benchmark Visualization

![Synthetic benchmark noise sensitivity](docs/figures/noise_sensitivity.png)

## 11. Fieldwork and Data Management Standardization

A proposed fieldwork protocol translates the pilot study findings into practical requirements for future utility mapping surveys.

The protocol addresses:

- Pre-survey planning.
- GPR and GNSS acquisition metadata.
- Raw data preservation and provenance.
- Vendor-specific metadata standardization.
- Signal and spatial quality control.
- Evidence classification.
- Depth estimation and uncertainty.
- Ground-truth verification.
- GIS delivery and traceability.

Read the [proposed fieldwork standardization protocol](docs/fieldwork_standardization_protocol.md).

The protocol is a research proposal, not a certified operational standard.

## 12. Repository Structure

```text
gpr-gis-utility-mapping/
├── src/
│   ├── 01_dataset_inventory.py
│   ├── 02_segy_header_audit.py
│   ├── 03_gpr_signal_processing.py
│   ├── 04_gpr_spatial_extraction.py
│   ├── 05_coordinate_diagnostics.py
│   ├── 06_segy_encoding_recovery.py
│   ├── 07_radarmap_metadata.py
│   ├── 08_relative_gis_integration.py
│   ├── 09_reflection_candidate_detection.py
│   ├── 10_hyperbola_assessment.py
│   └── 11_synthetic_benchmark.py
├── tests/
│   └── test_hyperbola_assessment.py
├── docs/
│   ├── fieldwork_standardization_protocol.md
│   └── figures/
├── requirements.txt
├── .gitignore
└── README.md
```

Raw data, processed binary files, generated GIS databases and unreviewed outputs are excluded from version control.

## 13. Installation and Reproducibility

The project was developed and tested using Python 3.12.10 on Windows.

Create a virtual environment:

```powershell
python -m venv .venv
```

Activate the environment:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

For real-data processing, obtain the original metadata files and project 07 archive from the dataset provider.

Place the metadata files in `data/metadata/` and extract the project archive under `data/raw/07/`.

Execute scripts 01 through 10 in numerical order from the repository root.

Run the independent synthetic benchmark:

```powershell
python src/11_synthetic_benchmark.py
```

Run the software tests:

```powershell
python -m pytest tests -v
```

## 14. Software Testing

The software test suite includes 13 tests covering:

- Analytical hyperbola calculations.
- Hyperbola symmetry and apex behaviour.
- Signal preprocessing.
- Input data preservation.
- Numerical stability.
- Curve sampling.
- Spatial coverage checks.
- Synthetic hyperbola acceptance.
- Horizontal reflection rejection.

Latest local test result:

```text
13 passed in 3.93s
```

These tests validate selected computational components rather than the entire field interpretation workflow.

## 15. Technologies

- Python
- NumPy
- pandas
- SciPy
- Matplotlib
- segyio
- GeoPandas
- Shapely
- PyProj
- Pyogrio
- GeoPackage
- pytest

## 16. Research Limitations

- Absolute coordinate reference system and metric scale remain unverified.
- Quantitative field ground-truth matching has not been completed.
- Local straight-track assumptions remain unverified.
- Time-zero and antenna-height corrections have not been applied.
- Synthetic experiments use analytical point-diffractor responses rather than full-wave electromagnetic simulations.
- Synthetic candidate locations are supplied to the assessment algorithm.
- End-to-end automatic detection performance has not been established.
- The synthetic benchmark exhibited unexpectedly higher acceptance rates at increased noise levels.
- Accepted synthetic cases exhibited a negative apex-position estimation bias.
- Fixed spatial assessment windows prevented complete assessment of 46 real reflection candidates.

## 17. Future Research

Future development will focus on:

- Coordinate encoding recovery and verified spatial referencing.
- GNSS and encoder integration.
- Adaptive hyperbola assessment windows.
- Survey trajectory segmentation.
- Time-zero calibration.
- Independent synthetic validation scenarios.
- Full-wave electromagnetic modelling.
- Quantitative field ground-truth verification.
- End-to-end utility detection benchmarking.
- Standardized uncertainty and quality reporting.

## 18. Author

Saeed Shaterian Bidgoli

M.Sc. Petroleum Engineering — Drilling and Production

Research interests: subsurface characterization, applied geophysics, numerical modelling, scientific computing, engineering data management and GIS-based infrastructure mapping.

## 19. Acknowledgements

The original GPR dataset and associated research are acknowledged through the dataset DOI and publication referenced above.

This repository represents an independent research and software development project and does not imply institutional affiliation with the original dataset providers.