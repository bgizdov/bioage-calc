# Biological Age — Multi-Model Feature Design

## Overview

Add multiple biological age calculation models alongside the existing PhenoAge, supporting side-by-side comparison in CLI and web UI. The PDF parser is extended to extract all useful biomarkers from lab reports; each model consumes the biomarkers it requires.

## Architecture

```
core/biological_age/
├── __init__.py              # exports all models + coordinator
├── base.py                  # abstract base class (BiologicalAgeModel)
├── phenoage.py              # PhenoAge (extracted from existing calculator.py)
├── kdm.py                   # Klemera-Doubal Method (new)
├── extended.py              # Extended biomarker model (new)
└── coordinator.py           # determines which models can run per exam
```

**Base class** (`BiologicalAgeModel`):
- `name: str` — display name
- `required_biomarkers: list[str]` — must be present to run
- `optional_biomarkers: list[str]` — improve accuracy but not required
- `calculate(chronological_age: float, biomarkers: dict) -> dict` — returns model results

**Coordinator**:
- Accepts available biomarkers from a parsed PDF
- Checks each model's requirements
- Runs models with sufficient data
- Returns `{model_name: result}` for all runnable models
- Each result includes a boolean `skipped: True/False` and `skip_reason` if applicable

## Models

### 1. PhenoAge (extract from existing calculator.py)

- **Biomarkers (9):** albumin, creatinine, glucose, CRP, lymphocyte%, MCV, RDW, ALP, WBC
- **Method:** Gompertz proportional hazards mortality model (Levine 2018)
- **Output:** phenoage, age_acceleration, mortality_risk
- **Reference:** Levine ME et al. Aging 2018;10(4):573-591

### 2. KDM — Klemera-Doubal Method

- **Biomarkers (10):** albumin, ALP, BUN, creatinine, CRP (log), HbA1c, total cholesterol, uric acid, WBC, systolic BP
- **Method:** Weighted reverse regression (Klemera & Doubal 2006)
- **Output:** kdm_age, kdm_acceleration
- **Implementation:** Uses regression coefficients from NHANES III training data (via BioAge R package reference implementation)
- **Reference:** Klemera P, Doubal S. Mech Ageing Dev 2006;127(2):240-248

### 3. Extended Model

- **Biomarkers:** ALL available from the expanded pool (PhenoAge biomarkers + cholesterol, HDL, LDL, triglycerides, HbA1c, BUN, ALT, uric acid, cystatin C, hemoglobin, platelets)
- **Method:** Elastic-net Cox regression (inspired by UK Biobank ENC model)
- **Output:** extended_age, extended_acceleration, confidence_score
- Falls back gracefully if many markers missing (reduced model or skip)
- Confidence score reflects proportion of available biomarkers

## Database Schema Extension

Extend `lab_results` table (SCHEMA_VERSION 6):

```sql
-- New biomarker columns
tot_cholesterol REAL, hdl REAL, ldl REAL, triglycerides REAL,
hba1c REAL, bun REAL, alt REAL, uric_acid REAL, cystatin_c REAL,
sbp REAL, hemoglobin REAL, platelets REAL,

-- New model result columns
kdm_age REAL, kdm_acceleration REAL,
extended_age REAL, extended_acceleration REAL, extended_confidence REAL
```

Existing PhenoAge columns unchanged. Previous results preserved with NULLs for new columns.

## PDF Parser Extension

Each of the 7 format parsers (A-G) in `pdf_parser.py` gets new biomarker pattern entries:

| Biomarker | Unit (stored) | Pattern keywords |
|-----------|---------------|------------------|
| Total cholesterol | mmol/L | total cholesterol, cholesterol, холестерол |
| HDL | mmol/L | hdl, hdl cholesterol |
| LDL | mmol/L | ldl, ldl cholesterol |
| Triglycerides | mmol/L | triglycerides, trigliceridi |
| HbA1c | % | hba1c, hemoglobin a1c, glycated hemoglobin |
| BUN | mmol/L | bun, blood urea nitrogen |
| ALT | U/L | alt, alanine aminotransferase, alat |
| Uric acid | umol/L | uric acid, пикочна киселина |
| Cystatin C | mg/L | cystatin c, цистатин c |
| Hemoglobin | g/L | hemoglobin, hgb, хемоглобин |
| Platelets | 10^3/uL | platelets, plt, тромбоцити |

Unit conversion applied (e.g., cholesterol mg/dL → mmol/L divided by 38.67).

## CLI Changes

### `scan` command
Show all runnable models in a table:
```
╭─ Biological Age Results (2026-04-22) ─────────────╮
│                                                     │
│ PhenoAge:    38.72y  (accel: -3.4y,  mort: 0.43%)  │
│ KDM:         40.15y  (accel: -1.8y)                 │
│ Extended:    39.50y  (accel: -2.1y,  conf: 0.87)    │
│                                                     │
│ Chron. Age:  42.15y                                  │
╰─────────────────────────────────────────────────────╯
```
Skipped models show `[skipped - missing: HbA1c, BUN]`.

### `report` command
Trajectory table with columns per model:
```
┌───────────┬───────┬──────────┬──────┬──────────┐
│ Date      │ Chron │ PhenoAge │ KDM  │ Extended │
├───────────┼───────┼──────────┼──────┼──────────┤
│ 2026-04-22│  42.2 │     38.7 │ 40.2 │     39.5 │
│ 2026-07-07│  42.4 │     39.5 │ 40.8 │     40.1 │
└───────────┴───────┴──────────┴──────┴──────────┘
```

## Web UI Changes

- Upload page: shows all extracted biomarkers (old + new), editable
- Results page: comparison table of all runnable models
- History page: Chart.js multi-line trajectory chart (one line per model)
- Each line shows model name; skipped dates show gaps

## Functional Age

Functional age (pushups, grip strength, etc.) remains in its own section — no change.

## Files Changed

| File | Change |
|------|--------|
| `core/calculator.py` | Extract PhenoAge to `phenoage.py`. Keep backward-compatible wrapper or remove. |
| `core/biological_age/__init__.py` | New — export models + coordinator |
| `core/biological_age/base.py` | New — abstract base class |
| `core/biological_age/phenoage.py` | New — PhenoAge from existing code |
| `core/biological_age/kdm.py` | New — KDM implementation |
| `core/biological_age/extended.py` | New — extended model |
| `core/biological_age/coordinator.py` | New — model dispatcher |
| `core/db.py` | Extend schema, save/load new columns |
| `core/pdf_parser.py` | Add new biomarker patterns to all formats |
| `cli/commands.py` | Show multiple models in scan/report |
| `web/app.py` | Store/display new biomarkers and model results |
| `web/templates/` | Multi-model comparison + multi-line chart |

## Testing

- Unit tests for each model's calculation (validate against known reference values)
- Unit tests for coordinator (correct model selection given biomarker availability)
- PDF parser tests with test samples containing new biomarkers
- DB migration tests (version 5→6 with existing data preserved)
- CLI tests for multi-model output format
- Web UI tests for multi-model display
