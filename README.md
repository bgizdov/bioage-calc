# PhenoAge Calculator

Calculate biological Phenotypic Age (PhenoAge) from medical lab result PDFs. Supports CLI and web interfaces.

PhenoAge is a biological age measure developed by Dr. Morgan Levine and colleagues (2018) — [PubMed 29676998](https://pubmed.ncbi.nlm.nih.gov/29676998/).

## Features

- Parse Bulgarian lab PDFs in 3 different formats
- Extract 9 biomarkers, convert units automatically
- Calculate PhenoAge, age acceleration, and 10-year mortality risk
- Track biological aging trajectory over time
- Web UI with file upload and interactive charts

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

## Web UI

- **Upload page** — upload PDF, edit extracted biomarkers, calculate
- **History page** — table of past results + Chart.js trajectory chart
- Current PhenoAge displayed using latest biomarkers + today's age

## Requirements

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) package manager

## Disclaimer

This tool is for educational and research purposes only. Not intended for medical diagnosis or treatment.

## Reference

Levine ME et al. "An epigenetic biomarker of aging for lifespan and healthspan." *Aging* 2018;10(4):573-591. doi:10.18632/aging.101414
