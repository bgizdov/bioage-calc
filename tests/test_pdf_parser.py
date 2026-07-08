import os
from phenoage_calc.pdf_parser import parse_pdf_results

INPUT_DIR = "input"


def test_parse_format_a():
    path = os.path.join(INPUT_DIR, "results-337196-2026-07-07.pdf")
    result = parse_pdf_results(path)
    assert result is not None
    assert result["patient_name"] == "Borislav Atanasov Gizdov"
    assert result["exam_date"] == "2026-07-07"
    bio = result["biomarkers"]
    assert "glucose" in bio
    assert "creatinine" in bio
    assert "mcv" in bio
    assert "rdw" in bio
    assert "egn" not in result or result["egn"] is not None


def test_parse_format_a_with_crp():
    path = os.path.join(INPUT_DIR, "results-325352-2026-04-22-1.pdf")
    result = parse_pdf_results(path)
    assert result is not None
    bio = result["biomarkers"]
    assert "crp" in bio
    assert abs(bio["crp"] - 0.053) < 0.001


def test_parse_format_b():
    path = os.path.join(INPUT_DIR, "14.05.2026 - Биохимия, Имунология.pdf")
    result = parse_pdf_results(path)
    assert result is not None
    assert result["patient_name"] == "БОРИСЛАВ АТАНАСОВ ГИЗДОВ"
    bio = result["biomarkers"]
    assert "crp" in bio
    assert abs(bio["crp"] - 0.04) < 0.01
    assert result.get("age") == 42


def test_parse_format_c():
    path = os.path.join(INPUT_DIR, "06.11.2025 - Хематология, Биохимия (кръвен анализ), Витамини - базов профил, Ендокринология, Туморни маркери, Имунология.pdf")
    result = parse_pdf_results(path)
    assert result is not None
    bio = result["biomarkers"]
    assert "albumin" in bio
    assert abs(bio["albumin"] - 48.0) < 1
    assert "glucose" in bio
    assert "alp" in bio
    assert "crp" in bio
    assert abs(bio["crp"] - 0.4) < 0.1
    assert result.get("age") == 41


def test_parse_nonexistent_file():
    result = parse_pdf_results("nonexistent.pdf")
    assert result is None


def test_parse_egn_extraction():
    path = os.path.join(INPUT_DIR, "results-337196-2026-07-07.pdf")
    result = parse_pdf_results(path)
    assert result is not None
    assert result.get("egn") == "8405020143"
