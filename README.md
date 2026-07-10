# PhenoAge Calculator

Calculate biological Phenotypic Age (PhenoAge) from medical lab result PDFs. Supports CLI and web interfaces.

PhenoAge is a biological age measure developed by Dr. Morgan Levine and colleagues (2018) — [PubMed 29676998](https://pubmed.ncbi.nlm.nih.gov/29676998/).

## Features

- Parse medical lab PDFs in 3 different formats
- Extract 9 biomarkers with automatic unit conversion
- Calculate PhenoAge, age acceleration, and 10-year mortality risk
- Track biological aging trajectory over time
- Web UI with file upload, biomarker editing, and Chart.js trajectory charts

## Quickstart

```bash
# Install
uv sync

# Scan PDFs from command line
uv run phenoage scan

# Launch web UI
uv run phenoage serve
# Open http://127.0.0.1:8000
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `phenoage scan [directory]` | Process PDFs from directory (default: ./input) |
| `phenoage report` | Show all results and trajectory |
| `phenoage info` | About PhenoAge and disclaimer |
| `phenoage serve` | Start web UI |

### Examples

```bash
# Scan PDFs and calculate PhenoAge
$ uv run phenoage scan

╭──────────────────────────────────────╮
│       Starting Input Directory Scan   │
│         PhenoAge CLI                  │
╰──────────────────────────────────────╯
Found 3 PDF file(s).

==================================================
Scanning: results-337196-2026-07-07.pdf
  Patient: John Doe
  Date:    2026-07-07
  Found:   glucose, creatinine, mcv, rdw

==================================================
Scanning: results-325352-2026-04-22-1.pdf
  Patient: Jane Smith
  Date:    2026-04-22
  Found:   crp, wbc

--- Exam: 2026-04-22 ---
Biomarkers:
  ✓ Glucose (mmol/L): 5.5
  ✓ Creatinine (umol/L): 80.0
  ✓ RDW (%): 13.0
  ✓ CRP (mg/dL): 0.053
  ~ Albumin (g/L): 45.0 [default]
  ~ ALP (U/L): 70.0 [default]
Chronological Age: 42.15 years

╭─ PhenoAge Result (2026-04-22) ─╮
│                                 │
│ Exam Date:    2026-04-22        │
│ Chron. Age:   42.15 years       │
│ PhenoAge:     38.72 years       │
│ Acceleration: -3.43 years       │
│ 10-Yr Mort.:  0.43%             │
│                                 │
│ Younger biological profile      │
╰─────────────────────────────────╯
```

```bash
# View all results with trajectory chart
uv run phenoage report

╭───────────────── Today's PhenoAge ─────────────────╮
│                                                     │
│ Chron.Age: 42.3  PhenoAge: 38.7  Accel: -3.4  Mort: 0.4% │
╰─────────────────────────────────────────────────────╯

╭─ Latest Biomarkers (2026-07-07) ────────────────────╮
│ Albumin     45.0  g/L                               │
│ Creatinine  80.0  umol/L                            │
│ Glucose      5.5  mmol/L                            │
│ CRP          0.1  mg/dL                             │
│ Lymphocyte  30.0  %                                 │
│ MCV         90.0  fL                                │
│ RDW         13.0  %                                 │
│ ALP         70.0  U/L                               │
│ WBC          5.5  10^3/uL                           │
╰─────────────────────────────────────────────────────╯

                    PhenoAge Progression
┌───────────┬────────┬───────┬───────┬──────────────────────────────┐
│ Date      │ Chrono │ Pheno │ Accel │ Bar                          │
├───────────┼────────┼───────┼───────┼──────────────────────────────┤
│ 2026-04-22│   42.2 │  38.7 │  -3.4 │ ████████████████████████░ 38.7│
│ 2026-05-14│   42.3 │  40.1 │  -2.2 │ ████████████████████████░ 40.1│
│ 2026-07-07│   42.4 │  39.5 │  -2.9 │ ████████████████████████░ 39.5│
│ Today     │   42.3 │  38.7 │  -3.4 │ ████████████████████████░ 38.7│
│ +10y      │   52.3 │  48.7 │  -3.4 │ ████████████████████████░ 48.7│
│ +20y      │   62.3 │  58.7 │  -3.4 │ ████████████████████████░ 58.7│
└───────────┴────────┴───────┴───────┴──────────────────────────────┘
Exp. death age (biomarkers held constant): 85.3y
```

## Web UI

- **Upload page** — upload PDF, edit extracted biomarkers, calculate
- **History page** — table of past results + Chart.js trajectory chart
  - PhenoAge trend colored green (younger) / red (older)
  - Projected trajectory +10 and +20 years
- Current PhenoAge displayed using latest biomarkers + today's age

```bash
uv run phenoage serve
# Open http://127.0.0.1:8000
```

## Biomarker Reference

| Biomarker | Unit | Typical range |
|-----------|------|---------------|
| Albumin | g/L | 35–50 |
| Creatinine | umol/L | 44–104 |
| Glucose | mmol/L | 3.3–5.6 |
| CRP | mg/dL | < 0.3 |
| Lymphocyte % | % | 20–40 |
| MCV | fL | 80–100 |
| RDW | % | 11.5–14.5 |
| ALP | U/L | 44–147 |
| WBC | 10³/µL | 4.0–10.0 |

Missing biomarkers are filled with population defaults; the scan command flags which values are parsed vs. defaulted.

## Requirements

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) package manager

## Disclaimer

This tool is for educational and research purposes only. Not intended for medical diagnosis or treatment.

## Reference

Levine ME et al. "An epigenetic biomarker of aging for lifespan and healthspan." *Aging* 2018;10(4):573-591. doi:10.18632/aging.101414
