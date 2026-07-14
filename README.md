# BioAge Calculator

Calculate biological age (PhenoAge, KDM, Extended) and functional age from medical lab results and physical fitness tests. Supports CLI and web interfaces with multiple aging models.

## Biological Age Models

| Model | Description | Biomarkers | Reference |
|-------|-------------|------------|-----------|
| **PhenoAge** | Mortality-based biological age (Levine 2018) | 9 clinical biomarkers | [PubMed 29676998](https://pubmed.ncbi.nlm.nih.gov/29676998/) |
| **KDM** | Klemera-Doubal Method — weighted regression approach | 10 biomarkers (≥7 required) | [PubMed 16318865](https://pubmed.ncbi.nlm.nih.gov/16318865/) |
| **Extended** | PhenoAge + extra biomarkers for deeper analysis | 20 biomarkers (≥9 required) | [PubMed 29676998](https://pubmed.ncbi.nlm.nih.gov/29676998/) |
| **Functional Age** | Physical fitness-based age from 7 tests | Push-ups, sit-rise, WHtR, grip, sit-and-reach, one-leg stand, reaction time | [Blueprint Protocol](https://blueprint.bryanjohnson.com/blogs/news/test-your-biological-age-for-0) |

## Features

- Parse medical lab PDFs in 7 different formats (English/Bulgarian)
- Extract 22 biomarkers with automatic unit conversion
- **Carry-forward imputation** — missing KDM/Extended biomarkers filled from most recent known values across all exam dates
- Calculate PhenoAge, KDM age, Extended age, and Functional Age
- Age acceleration and 10-year mortality risk
- Track biological aging trajectory over time with +10y/+20y projections
- Web UI with file upload, biomarker editing, and Chart.js trajectory charts
- Color-coded biomarker values with reference ranges (optimal/normal/borderline/out-of-range)

## Quickstart

```bash
# Install
uv sync

# Scan PDFs from command line
uv run bioage scan

# Launch web UI
uv run bioage serve
# Open http://127.0.0.1:8000
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `bioage scan [directory]` | Process PDFs from directory (default: ./input) |
| `bioage report` | Show all results, biomarkers, and trajectory |
| `bioage info` | About biological age models and disclaimer |
| `bioage serve` | Start web UI |
| `bioage functional` | Enter physical fitness tests and calculate functional age |
| `bioage reset` | Delete all stored data |

### Scan

```bash
uv run bioage scan ./input
```

Scans all PDFs in the directory, groups by exam date, extracts biomarkers, and calculates all biological age models. Missing biomarkers are prompted for with sensible defaults. SBP (systolic blood pressure) is prompted once and applied to all exams.

### Report

```bash
uv run bioage report
```

Displays a comprehensive report:

```
╭───────────────────────── Today's Biological Age ─────────────────────────╮
│ Chron.Age: 40.0 yrs  PhenoAge: 36.5 yrs  Accel: -3.5  Mortality: 1.2%  │
│ KDM: 35.0 yrs  Ext: 36.5 yrs  Func: 37.0 yrs                            │
╰─────────────────────────────────────────────────────────────────────────╯

╭─────────────────────────────────────── Latest Biomarkers ────────────────────────────────────────╮
│ Albumin      46.0  g/L       35–52 (≥45 ≤52)                                                     │
│ Creatinine   80.0  umol/L    59–104 (≥70 ≤95)                                                     │
│ Glucose      5.00  mmol/L   3.9–6.1 (≥4.0 ≤5.6)                                                 │
│ CRP          0.10  mg/dL    <0.3 (<0.1)                                                          │
│ ...                                                                                               │
│ Tot. Chol.   4.80  mmol/L   <5.2 (<5.0)                                                          │
│ BUN          5.5   mmol/L   2.8–8.0 (≥3.5 ≤7.0)                                                  │
│ SBP         118.0  mmHg     <130 (<120)                                                           │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯

                     Biological Age Progression
┏━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━┳━━━━━━━┳━━━━━━━┳━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Date        ┃ Chrono ┃ Pheno ┃ Accel ┃   KDM ┃   Ext ┃ Bar                           ┃
┡━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━╇━━━━━━━╇━━━━━━━╇━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 2020-01-15  │   34.0 │  32.0 │  -2.0 │     - │  32.0 │ ████████████░░░░░░░░░░░░ 32.0 │
│ ...          │   ...  │  ...  │  ...  │  ...  │  ...  │ ...                           │
│ 2024-01-15  │   38.0 │  35.0 │  -3.0 │  34.0 │  35.0 │ █████████████░░░░░░░░░░░ 35.0 │
│ Today       │   40.0 │  36.5 │  -3.5 │  35.0 │  36.5 │ █████████████░░░░░░░░░░░ 36.5 │
│ +10y        │   50.0 │  45.0 │  -5.0 │  44.0 │  45.5 │ █████████████████░░░░░░░ 45.0 │
│ +20y        │   60.0 │  53.5 │  -6.5 │  53.0 │  54.0 │ █████████████████████░░░ 53.5 │
└─────────────┴────────┴───────┴───────┴───────┴───────┴───────────────────────────────┘
Exp. death age (biomarkers held constant): 84.0y

Functional Age Results
┏━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━┓
┃ Date        ┃ Sex   ┃ Func Age ┃ Sys   ┃ Push-ups ┃ Sit Rise ┃ WHtR   ┃ Grip   ┃ S&R      ┃
┣━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━┫
│ 2024-01-15  │ male  │ 37.0     │ met  │ 35       │ 9.0      │  0.45  │ 45     │ 10.0     │
└─────────────┴───────┴──────────┴───────┴──────────┴──────────┴────────┴────────┴──────────┘
```

Biomarker values are color-coded:
- **Green** — within optimal range
- **Yellow** — within normal but outside optimal
- **Red** — outside normal range

### Functional Age

```bash
# Enter physical fitness tests interactively
uv run bioage functional
```

Tests: push-ups, sit-rise test, waist-to-height ratio, grip strength, sit-and-reach, one-leg stand, reaction time. Supports metric and imperial units.

## All Biomarkers

| Biomarker | Unit | Normal Range | Optimal Range |
|-----------|------|-------------|---------------|
| Albumin | g/L | 35–52 | 45–52 |
| Creatinine | umol/L | 59–104 | 70–95 |
| Glucose | mmol/L | 3.9–6.1 | 4.0–5.6 |
| CRP | mg/dL | <0.3 | <0.1 |
| Lymphocyte % | % | 20–40 | 25–35 |
| MCV | fL | 80–100 | 85–95 |
| RDW | % | 11.5–14.5 | 11.5–13.5 |
| ALP | U/L | 30–120 | 40–100 |
| WBC | 10³/µL | 4.0–10.0 | 4.5–8.5 |
| Total Cholesterol | mmol/L | <5.2 | <5.0 |
| HDL | mmol/L | >1.0 | >1.3 |
| LDL | mmol/L | <3.0 | <2.6 |
| Triglycerides | mmol/L | <1.7 | <1.5 |
| HbA1c | % | <5.7 | <5.3 |
| BUN | mmol/L | 2.8–8.0 | 3.5–7.0 |
| ALT | U/L | <40 | <30 |
| Uric Acid | µmol/L | 200–430 | 200–380 |
| Cystatin C | mg/L | 0.5–1.2 | 0.5–1.0 |
| SBP | mmHg | <130 | <120 |
| Hemoglobin | g/dL | 13–18 | 13.5–17.5 |
| Platelets | 10³/µL | 150–400 | 150–350 |

Missing biomarkers for KDM/Extended models are filled from the most recent available value across all exam dates (carry-forward imputation). SBP is prompted once per scan session.

## Web UI

- **Upload page** — upload PDF, edit extracted biomarkers, calculate all models
- **History page** — table of past results + Chart.js trajectory chart
- Trajectory shows PhenoAge, KDM, Extended, and Chronological Age with +10y/+20y projections

```bash
uv run bioage serve
# Open http://127.0.0.1:8000
```

## Requirements

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) package manager

## Disclaimer

This tool is for educational and research purposes only. Not intended for medical diagnosis or treatment.

## References

- Levine ME et al. "An epigenetic biomarker of aging for lifespan and healthspan." *Aging* 2018;10(4):573-591. [PubMed 29676998](https://pubmed.ncbi.nlm.nih.gov/29676998/)
- Klemera P, Doubal S. "A new approach to the concept and computation of biological age." *Mech Ageing Dev* 2006;127(3):240-8. [PubMed 16318865](https://pubmed.ncbi.nlm.nih.gov/16318865/)
- Functional Age protocol adapted from [Blueprint](https://blueprint.bryanjohnson.com/blogs/news/test-your-biological-age-for-0)
