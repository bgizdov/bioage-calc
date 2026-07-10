import os
import pytest
from core.pdf_parser import parse_pdf_results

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


def test_parse_drlogy_cbc():
    path = os.path.join("test_samples", "drlogy-cbc.pdf")
    result = parse_pdf_results(path)
    assert result is not None
    assert result["patient_name"] == "Yash M. Patel"
    bio = result["biomarkers"]
    assert "mcv" in bio and abs(bio["mcv"] - 87.75) < 0.1
    assert "rdw" in bio and abs(bio["rdw"] - 13.6) < 0.1
    assert "wbc" in bio and abs(bio["wbc"] - 9.0) < 0.1
    assert "lymph_percent" in bio and abs(bio["lymph_percent"] - 31.0) < 0.1


def test_parse_drlogy_cmp():
    path = os.path.join("test_samples", "drlogy-cmp.pdf")
    result = parse_pdf_results(path)
    assert result is not None
    assert result["patient_name"] == "Yash M. Patel"
    bio = result["biomarkers"]
    assert "albumin" in bio and abs(bio["albumin"] - 20.0) < 0.1
    assert "glucose" in bio and abs(bio["glucose"] - 5.56) < 0.1
    assert "alp" in bio and abs(bio["alp"] - 15.4) < 0.1
    assert "creatinine" in bio and abs(bio["creatinine"] - 88.4) < 0.1


def test_parse_ec3():
    path = os.path.join("test_samples", "ec3-comprehensive.pdf")
    result = parse_pdf_results(path)
    assert result is not None
    bio = result["biomarkers"]
    assert "wbc" in bio and abs(bio["wbc"] - 6.4) < 0.1
    assert "mcv" in bio and abs(bio["mcv"] - 95.0) < 0.1
    assert "rdw" in bio and abs(bio["rdw"] - 13.7) < 0.1
    assert "lymph_percent" in bio and abs(bio["lymph_percent"] - 32.12) < 0.1
    assert "glucose" in bio and abs(bio["glucose"] - 4.61) < 0.1
    assert "creatinine" in bio and abs(bio["creatinine"] - 78.7) < 0.1
    assert "albumin" in bio and abs(bio["albumin"] - 45.0) < 0.1
    assert "alp" in bio and abs(bio["alp"] - 55.0) < 0.1


def test_parse_labcorp():
    path = os.path.join("test_samples", "labcorp-cd4.pdf")
    result = parse_pdf_results(path)
    assert result is not None
    assert result["exam_date"] == "2025-01-21"
    bio = result["biomarkers"]
    assert "wbc" in bio and abs(bio["wbc"] - 5.4) < 0.1
    assert "mcv" in bio and abs(bio["mcv"] - 92.0) < 0.1
    assert "rdw" in bio and abs(bio["rdw"] - 12.7) < 0.1
    assert "lymph_percent" in bio and abs(bio["lymph_percent"] - 42.0) < 0.1


def test_unit_conversion_functions():
    from core.pdf_parser import _convert_cholesterol, _convert_triglycerides, _convert_bun, _convert_uric_acid
    assert _convert_cholesterol(200) == pytest.approx(5.17, rel=0.1)
    assert _convert_triglycerides(150) == pytest.approx(1.69, rel=0.1)
    assert _convert_bun(20) == pytest.approx(7.14, rel=0.1)
    assert _convert_uric_acid(6.0) == pytest.approx(356.9, rel=0.1)


def test_new_biomarker_names_defined():
    from core.pdf_parser import NEW_BIOMARKER_NAMES_EN, NEW_BIOMARKER_NAMES_BG
    expected_keys = {
        "tot_cholesterol", "hdl", "ldl", "triglycerides",
        "hba1c", "bun", "alt", "uric_acid", "cystatin_c",
        "hemoglobin", "platelets",
    }
    assert expected_keys.issubset(NEW_BIOMARKER_NAMES_EN.keys())
    assert expected_keys.issubset(NEW_BIOMARKER_NAMES_BG.keys())


def test_parse_umc():
    path = os.path.join("test_samples", "pdfco-blood-report.pdf")
    result = parse_pdf_results(path)
    assert result is not None
    assert result["patient_name"] == "Doe, John"
    assert result["exam_date"] == "2014-02-10"
    bio = result["biomarkers"]
    assert "wbc" in bio and abs(bio["wbc"] - 6.9) < 0.1
    assert "mcv" in bio and abs(bio["mcv"] - 109.6) < 0.1
    assert "rdw" in bio and abs(bio["rdw"] - 16.0) < 0.1
    assert "lymph_percent" in bio and abs(bio["lymph_percent"] - 36.0) < 0.1
