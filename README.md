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

## Automated Fieldwork Quality Assurance and Quality-Aware GIS

### Research objective

Reliable underground utility mapping requires more than automated
reflection detection. It requires traceable field observations,
consistent acquisition metadata, reproducible signal processing,
defensible spatial referencing, and explicit assessment of data
fitness for engineering applications.

The extended framework operationalizes selected requirements of
the proposed fieldwork standardization protocol through an
automated, rule-based QA/QC engine and quality-aware GIS integration.

### Automated QA/QC architecture

The framework independently inspects raw RadarMap SEG-Y files
and integrates upstream processing, metadata, signal, spatial,
and provenance records.

The assessment covers eight quality dimensions:

- Data provenance and file integrity
- Cross-stage data integration
- Binary structural integrity
- Signal quality
- Acquisition metadata consistency
- Relative spatial geometry
- Absolute spatial referencing
- Depth estimation and calibration

The QA engine uses four explicit assessment states:

| Status | Interpretation |
|---|---|
| PASS | Defined criterion satisfied |
| WARNING | Potential issue requiring engineering review |
| FAIL | Defined criterion not satisfied |
| UNKNOWN | Insufficient evidence for a defensible decision |

Status aggregation follows the precedence:

`FAIL > UNKNOWN > WARNING > PASS`

Unknown information is not treated as evidence of conformity.
No arbitrary weighted quality score is imposed.

### Real-data QA/QC results

The framework was applied to 29 real GPR profiles from four
survey activities, comprising 5,491 traces and 2,811,392
amplitude samples.

| Metric | Result |
|---|---:|
| Survey activities | 4 |
| GPR profiles | 29 |
| GPR traces | 5,491 |
| Amplitude samples | 2,811,392 |
| Executed quality checks | 812 |
| PASS | 599 |
| WARNING | 68 |
| FAIL | 0 |
| UNKNOWN | 145 |
| Constant-amplitude traces | 0 |
| Entirely zero traces | 0 |
| Numerical-limit amplitude samples | 349 |

All 29 profiles satisfied the implemented provenance,
structural integrity, and cross-stage integration checks.

The numerical-limit samples represent potential saturation
indicators rather than independently confirmed signal clipping.

The absence of FAIL classifications does not imply complete
data conformity or operational certification.

### Fitness-for-purpose assessment

The framework evaluates suitability for distinct engineering
applications rather than assigning a universal quality score.

| Application | PASS | WARNING | FAIL | UNKNOWN |
|---|---:|---:|---:|---:|
| Signal analysis | 19 | 10 | 0 | 0 |
| Time-domain interpretation | 0 | 29 | 0 | 0 |
| Relative spatial mapping | 0 | 29 | 0 | 0 |
| Quantitative depth estimation | 0 | 0 | 0 | 29 |
| Absolute spatial mapping | 0 | 0 | 0 | 29 |

Quantitative depth estimation and absolute utility mapping
remain unverified because the necessary calibration and
spatial-reference evidence is incomplete.

![Fieldwork QA/QC dashboard](docs/figures/fieldwork_qa_dashboard.png)

### Quality-aware GIS integration

Profile-level quality classifications are integrated into
eight GeoPackage layers using validated relational joins.

| Survey activity | Trace features | Profile features |
|---|---:|---:|
| 07.1 | 1,357 | 9 |
| 07.2 | 1,057 | 8 |
| 07.3 | 1,617 | 1 |
| 07.4 | 1,460 | 11 |
| **Total** | **5,491** | **29** |

The resulting GeoPackage contains 5,520 spatial features
with profile-level quality information.

The export workflow verifies:

- Feature counts
- Profile and trace identifiers
- Relational join completeness
- Geometry validity
- Exact geometry preservation during export
- Preservation of QA status attributes
- Preservation of the existing CRS state
- Coverage of all 29 profile identifiers

Quality attributes inherited by individual trace features
represent profile-level assessments, not independently
validated trace-level quality classifications.

No geographic CRS or metric coordinate scale is assigned
without supporting evidence.

#### Example quality-aware maps

The following maps use independent local coordinate origins
and unverified native coordinate units.

![Survey 07.1](docs/figures/07.1_quality_aware_map.png)

![Survey 07.2](docs/figures/07.2_quality_aware_map.png)

![Survey 07.3](docs/figures/07.3_quality_aware_map.png)

![Survey 07.4](docs/figures/07.4_quality_aware_map.png)

### Software verification

The project currently includes 44 successfully executed
automated software tests:

- 13 tests for physical hyperbola assessment and signal processing.
- 31 tests for QA/QC utility functions and binary-data inspection.

The QA/QC tests cover status aggregation, metadata parsing,
binary file integrity, sampling inconsistencies, constant
traces, potential saturation, unsupported formats, truncated
files, and cryptographic hashing.

The GIS integration module additionally performs runtime
validation and GeoPackage read-back checks.

Dedicated GIS unit tests and comprehensive integration tests
of every profile-level QA decision remain future work.

Software verification does not establish field utility
detection accuracy.

### Reproducing the extended workflow

After completing the preceding processing stages, run:

```bash
python src/12_fieldwork_quality_assurance.py
python src/13_quality_aware_gis_integration.py
python -m pytest tests -v
```

### Published results

- [Fieldwork QA/QC summary](docs/results/fieldwork_qa_summary.json)
- [Survey activity QA summary](docs/results/fieldwork_qa_activity_summary.csv)
- [Quality-aware GIS summary](docs/results/quality_aware_gis_summary.json)
- [GIS layer validation results](docs/results/quality_aware_gis_layers.csv)

### Engineering significance

The extended workflow demonstrates how field acquisition
records, vendor-specific metadata, signal processing,
physical interpretation, automated quality assessment,
and spatial data management can be integrated into a
reproducible engineering decision-support framework.

The implementation is a research prototype, not a certified
utility mapping standard or an operationally validated
utility detection system.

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

## Cross-Site Workflow Transferability Assessment

The published v0.2.0 framework (commit f342758) was evaluated
on an additional survey site (Site 04) in an isolated Git
worktree, preserving the original Site 07 results.

The assessment retained the existing processing workflow
and QA/QC rule version 1.0.0.

### Comparative results

| Metric | Site 07 | Site 04 | Combined |
|---|---:|---:|---:|
| Survey activities | 4 | 8 | 12 |
| GPR profiles | 29 | 28 | 57 |
| Traces | 5491 | 5284 | 10775 |
| Amplitude samples | 2811392 | 2705408 | 5516800 |
| Nominal survey length (m) | 109.24 | 105.12 | 214.36 |
| QA/QC checks | 812 | 784 | 1596 |
| PASS | 599 | 567 | 1166 |
| WARNING | 68 | 77 | 145 |
| FAIL | 0 | 0 | 0 |
| UNKNOWN | 145 | 140 | 285 |
| Quality-aware GIS layers | 8 | 16 | 24 |
| Spatial features | 5520 | 5312 | 10832 |

### Cross-site quality differences

Signal-quality warnings affected 10 of 29 profiles
(34.48%) at Site 07 and 21 of 28 profiles (75.00%)
at Site 04.

Zero-displacement coordinate steps accounted for
63.46% and 77.80% of consecutive within-profile
coordinate transitions, respectively.

Numerical-limit amplitude samples increased from
349 at Site 07 to 512 at Site 04. These observations
indicate potential saturation rather than confirmed clipping.

All 57 profiles passed the implemented provenance,
structural integrity and integration assessments.

### Engineering interpretation

The results provide evidence of workflow transferability
across two survey sites within the same dataset collection.

The framework identified differences in signal quality
and spatial sampling while preserving explicit uncertainty
classifications.

Absolute spatial referencing and quantitative depth
estimation remain unverified at both sites.

The assessment does not establish transferability across
different acquisition hardware, independent field detection
accuracy, or operational compliance with certified standards.

### Site 04 results

- [QA/QC summary](docs/results/site04/fieldwork_qa_summary.json)
- [GIS integration summary](docs/results/site04/gis_integration_summary.json)
- [Quality-aware GIS summary](docs/results/site04/quality_aware_gis_summary.json)
- [Profile-level QA results](docs/results/site04/fieldwork_qa_profile_results.csv)
- [Issue register](docs/results/site04/fieldwork_qa_issue_register.csv)
- [Metadata standardization](docs/results/site04/radarmap_metadata_summary.json)
