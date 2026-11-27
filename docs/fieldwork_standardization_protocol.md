# Proposed GPR Fieldwork and Data Management Protocol

**Version:** 0.3
**Status:** Research prototype — not an operationally certified standard  
**Application:** Underground utility mapping using GPR and GIS

## 1. Purpose

This protocol proposes a reproducible workflow for acquiring, documenting, processing, assessing and managing ground-penetrating radar data for underground utility mapping.

The proposed requirements are informed by a Site 07 pilot comprising 29 real GPR profiles from four survey activities and a candidate-conditioned synthetic benchmark comprising 576 experimental cases. Subsequent QA/QC and GIS workflow assessment covers 121 profiles from 18 survey activities across Sites 04, 06 and 07. The latter assessment does not extend the scope of the pilot reflection-detection benchmark.

## 2. Pre-Survey Planning

Before field acquisition, the following information should be documented:

- Project and survey identifiers.
- Survey objectives and required positional accuracy.
- Existing utility records and available reference drawings.
- Expected utility types, materials and dimensions.
- Surface conditions, soil characteristics and groundwater conditions.
- Survey boundaries and planned acquisition trajectories.
- Required coordinate reference system and vertical datum.
- Equipment configuration and calibration procedures.
- Site safety requirements and responsible personnel.

## 3. Field Data Acquisition

Each survey activity should record:

- Acquisition date and time, including time zone.
- Operator and equipment identifiers.
- GPR antenna frequency and antenna configuration.
- Antenna height above the ground.
- Trace spacing and sampling interval.
- Recording time window and samples per trace.
- Time-zero calibration method.
- Assumed or measured relative dielectric permittivity.
- GNSS receiver configuration and positioning quality.
- Coordinate units, axis order and reference system.
- Survey direction and trajectory changes.
- Field markers and reference-point observations.

Where positioning quality is inadequate, the affected traces should be explicitly flagged rather than silently corrected.

## 4. Raw Data Preservation

Original acquisition files should be preserved without modification.

The data management system should maintain:

- Original file names and relative paths.
- File size and checksum.
- Acquisition software and version.
- Binary format and byte order.
- Original textual and trace headers.
- Dataset provenance and licensing information.
- Processing history and software versions.

Processed datasets should be stored separately from raw observations.

## 5. Metadata Standardization

Vendor-specific metadata should be decoded and mapped to a documented common schema.

The pilot dataset demonstrated that RadarMap SEG-Y files may contain vendor-specific conventions, including time values expressed in picoseconds.

Consequently, standard SEG-Y assumptions should not be applied without verification.

Required standardized fields include:

| Field | Description |
|---|---|
| survey_id | Unique survey activity identifier |
| profile_id | Unique acquisition profile identifier within a survey |
| trace_index | Trace position in the acquisition sequence |
| sample_interval_ns | Verified temporal sampling interval |
| trace_spacing_m | Documented nominal trace spacing |
| relative_permittivity | Assumed or measured dielectric constant |
| source_x_raw | Original source X coordinate |
| source_y_raw | Original source Y coordinate |
| coordinate_scalar | Original coordinate scaling field |
| coordinate_units | Verified units or explicit unknown status |
| crs_identifier | Verified coordinate reference system |
| time_zero_ns | Applied time-zero correction, if available |
| positioning_quality | Positioning quality information |
| processing_version | Processing workflow version |

Unknown values must remain explicitly unknown.

## 6. Signal Quality Control

Each radargram should undergo automated structural and signal checks:

- File readability and binary format consistency.
- Expected number of samples per trace.
- Missing or nonfinite amplitude values.
- Signal values at the numerical representation limits.
- Trace-to-trace consistency.
- Direct-wave and background interference.
- Potential ringing and multiple reflections.
- Processing parameter consistency.

Numerical limit samples should be reported as potential saturation indicators rather than automatically classified as confirmed clipping.

## 7. Spatial Quality Control

Spatial validation should include:

- Coordinate completeness.
- Coordinate scaling and encoding checks.
- Consecutive repeated positions.
- Positioning discontinuities.
- Comparison with documented survey trajectories.
- Comparison between encoder-based distance and verified spatial distance.
- Identification of turning points and acquisition direction changes.
- Verification of coordinate reference system and metric scale.

Repeated coordinates must not automatically be interpreted as stationary antenna positions.

When the coordinate reference system or metric scale cannot be verified, spatial products should be classified as exploratory relative geometry.

## 8. Signal Processing and Interpretation

The processing workflow may include:

1. DC-offset removal.
2. Dewow filtering.
3. Background subtraction.
4. Controlled time-dependent gain.
5. Envelope-based reflection candidate detection.
6. Physics-based hyperbola assessment.
7. Depth sensitivity analysis.

All processing parameters should be documented and reproducible.

Reflection candidates should remain distinguishable from confirmed underground utilities.

## 9. Evidence Classification

Interpretation records should use explicit evidence levels.

| Level | Classification | Required evidence |
|---|---|---|
| E0 | Raw observation | Original acquisition record |
| E1 | Reflection candidate | Signal-based anomaly detection |
| E2 | Model-supported candidate | Exploratory physical-model support |
| E3 | Corroborated interpretation | Independent supporting observations |
| E4 | Ground-truth verified utility | Documented physical verification and defensible spatial correspondence |

These evidence levels are proposed project-specific categories and do not represent certification under an existing utility mapping standard.

## 10. Depth Estimation and Uncertainty

Depth estimates should document:

- Electromagnetic propagation velocity.
- Relative dielectric permittivity.
- Time-zero correction.
- Antenna-height correction.
- Assumptions concerning medium homogeneity.
- Local survey trajectory geometry.
- Model-fitting uncertainty.

Where these factors remain unresolved, calculated depths should be reported as apparent or scenario-based estimates.

## 11. Ground-Truth Verification

Where available, trial trench observations, excavation records and independently surveyed utility positions should be used for verification.

A valid comparison requires a documented spatial relationship between the GPR acquisition trajectory and the ground-truth observations.

A survey map or excavation photograph alone is insufficient to establish a quantitative positional match.

Unverified candidates must not be promoted to confirmed utilities.

## 12. GIS Data Management

The proposed GIS delivery structure includes:

- Survey activity records.
- Acquisition profile lines.
- Individual trace positions.
- Reflection candidate records.
- Physical-model assessment results.
- Ground-truth observations.
- Quality-control flags.
- Processing and provenance metadata.

Each interpretation should retain a traceable relationship to the original survey, profile and trace.

Absolute geospatial delivery requires verified coordinate reference information.

## 13. Pilot Study Findings (Site 07)

The exploratory workflow processed:

- 29 real GPR profiles.
- 5,491 traces.
- 2,811,392 amplitude samples.
- 109.24 metres of nominal acquisition length.
- Eight GIS layers with verified feature counts.
- 129 reflection candidates.
- Three candidates satisfying exploratory hyperbola-support criteria.

The spatial audit identified 3,466 consecutive zero-coordinate steps. The absolute coordinate reference system and metric scale remain unverified.

The synthetic benchmark included 576 candidate-conditioned experiments and achieved:

- Sensitivity: 93.75%.
- Specificity: 100%.
- Accuracy: 96.875%.
- Mean absolute apparent-depth error: approximately 0.0412 m among accepted positive cases.

These results describe the analytical synthetic benchmark, not field utility detection accuracy.

## 14. Known Limitations

- Absolute CRS and metric scale remain unverified.
- Field ground-truth matching has not been completed.
- Local straight-track assumptions have not been independently verified.
- Time-zero and antenna-height corrections have not been applied.
- The synthetic benchmark uses an analytical point-diffractor model rather than full-wave electromagnetic simulation.
- Candidate positions are supplied to the synthetic assessment algorithm.
- End-to-end automatic detection performance has not been established.
- Increasing synthetic noise unexpectedly improved the acceptance rate under the tested conditions.
- Accepted synthetic targets exhibited a negative apex-position estimation bias.
- The fixed spatial assessment window excluded 46 real reflection candidates from complete model assessment.

## 15. Future Development

Future work should investigate:

- Vendor-specific coordinate encoding.
- Verified GNSS and encoder integration.
- Adaptive assessment windows.
- Automated trajectory segmentation.
- Time-zero calibration.
- Independent synthetic test scenarios.
- Full-wave electromagnetic modelling.
- Quantitative field ground-truth validation.
- End-to-end detection performance.
- Standardized uncertainty reporting.
- Interoperability with established utility mapping standards.

## 16. Conclusion

Reliable underground utility mapping requires more than reflection detection. It requires traceable acquisition records, standardized metadata, defensible spatial referencing, reproducible processing, uncertainty assessment and independent verification.

The proposed protocol provides a research-oriented foundation for integrating these requirements into a unified GPR–GIS workflow.

## 17. Operationalization of Quality Assurance Requirements

### 17.1 Automated quality assessment

Selected requirements of this protocol have been implemented
in a reproducible Python-based QA/QC engine.

The implementation evaluates data provenance, structural
integrity, metadata consistency, signal quality, spatial
geometry, and calibration evidence.

Each quality check records:

- Survey and profile identifiers
- Source file
- Rule identifier
- Quality dimension
- Observed value
- Assessment criterion
- Assessment status
- Rule version

The implemented rule version is 1.0.0.

### 17.2 Quality decision policy

Four assessment states are used:

- PASS: the defined criterion is satisfied.
- WARNING: an observed issue requires engineering review.
- FAIL: the defined criterion is not satisfied.
- UNKNOWN: available evidence is insufficient.

For aggregate assessments, the decision precedence is:

FAIL > UNKNOWN > WARNING > PASS.

The policy prevents missing calibration or spatial-reference
information from being interpreted as successful verification.

### 17.3 Fitness-for-purpose classification

Data suitability is evaluated separately for:

1. Signal analysis.
2. Time-domain interpretation.
3. Relative spatial mapping.
4. Quantitative depth estimation.
5. Absolute spatial mapping.

Passing a signal-quality assessment does not imply that the
same data are suitable for absolute utility localization.

### 17.4 Pilot implementation results (Site 07)

The automated QA/QC engine executed 812 quality checks
across 29 real GPR profiles and 5,491 traces.

The resulting classifications were:

- 599 PASS.
- 68 WARNING.
- 0 FAIL.
- 145 UNKNOWN.

All 29 profiles passed the implemented provenance,
structural integrity, and integration assessments.

Absolute spatial mapping and quantitative depth estimation
remain unverified for all profiles.

### 17.5 Spatial quality information delivery (Site 07 pilot)

Profile-level quality attributes have been integrated into
eight GIS layers containing 5,491 trace points and 29
profile lines.

Exported layers undergo automated relational validation,
feature-count verification, geometry validation, and
read-back comparison.

Quality information inherited by trace features must remain
explicitly identified as profile-level assessment information.

### 17.6 Verification and implementation boundaries

The project has successfully executed 62 automated software tests: 13 original tests, 31 QA/QC tests and 18 cross-site analysis tests.

The GIS integration workflow includes runtime validation
and read-back checks.

The implemented rules represent a research-oriented
operationalization of selected protocol requirements.
They do not establish conformity with an accredited
utility mapping standard.

The following requirements remain open:

- Independent coordinate-reference verification.
- Metric-scale verification.
- Independent propagation-velocity calibration.
- Time-zero and antenna-height correction.
- Automated enforcement of interpretation evidence levels.
- Comprehensive integration testing.
- Quantitative field ground-truth validation.
- Operational acceptance criteria validated with field experts.


### 17.7 Multi-site implementation and quality reporting

The frozen v0.2.0 workflow and QA rule version 1.0.0 were applied across Sites 04, 06 and 07. The cross-site analysis (version 1.1.0) covers 121 profiles, 18 survey activities, 23,675 traces and 12,121,600 amplitude samples. A total of 3,388 check executions (28 per profile) produced 2,446 PASS, 337 WARNING, zero FAIL and 605 UNKNOWN outcomes. All profiles passed the implemented provenance, structural and integration assessments. Absolute mapping and quantitative depth remain UNKNOWN for all profiles.

Quality-aware GIS delivery comprises 36 layers across three separate GeoPackages, containing 23,675 trace points and 121 profile lines. Geometry and CRS attributes were preserved during quality-attribute integration; preservation does not establish spatial accuracy.

| Indicator | Site 04 | Site 06 | Site 07 |
|---|---:|---:|---:|
| Profiles | 28 | 64 | 29 |
| Zero-coordinate transitions (%) | 77.80 | 90.71 | 63.46 |
| Numerical-limit samples per million | 189.25 | 1169.30 | 124.14 |
| Signal-warning profiles (%) | 75.00 | 100.00 | 34.48 |

For comparable reporting, the following requirements are proposed:

- Retain site, survey-activity and profile identifiers and their hierarchical relationships.
- Report zero-coordinate transitions relative to the number of consecutive within-profile transitions, excluding transitions between profiles.
- Report numerical-limit samples relative to the total number of amplitude samples, preferably per million samples.
- Report warning frequencies with explicit denominators and rule versions; distinguish check-level and profile-level frequencies.
- Distinguish pooled weighted indicators from unweighted profile-level statistics.
- Preserve missing calibration and referencing evidence as UNKNOWN rather than PASS.
- Review binary and trace-header sampling interval discrepancies before quantitative time or depth interpretation.
- Investigate repeated coordinate records using independently documented positioning update rates, encoder information and acquisition trajectories.
- Investigate numerical-limit observations using acquisition settings and instrument evidence before classifying clipping.
- Preserve original observations and document any correction, calibration or exclusion.

### 17.8 Statistical interpretation and implementation boundaries

Descriptive statistics, empirical cumulative distributions and Spearman rank associations can support engineering review of quality heterogeneity. Profiles within survey activities and activities within sites are not assumed independent. Pooled correlations must not be interpreted as causal or confirmatory evidence. The selected sites are not a randomized sample of acquisition conditions.

The three-site results support exploratory workflow transferability within the same dataset collection, not transferability across different acquisition hardware or certified operational performance. Reflection detection and hyperbola assessment were not repeated on Sites 04 and 06. The E0–E4 evidence scheme remains proposed rather than automatically enforced. Operational acceptance thresholds require independent field evidence and expert review.

See the [cross-site analysis summary](results/cross_site/cross_site_analysis_summary.json) and [rule-level results](results/cross_site/cross_site_qa_rule_summary.csv).
