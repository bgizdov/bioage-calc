import pytest
from core.biological_age.coordinator import BioAgeCoordinator, create_default_coordinator


def test_coordinator_registers_models():
    c = create_default_coordinator()
    assert "PhenoAge" in c.model_names
    assert "KDM" in c.model_names
    assert "Extended" in c.model_names


def test_coordinator_skips_missing_biomarkers():
    c = create_default_coordinator()
    results = c.run_all(40.0, {"albumin": 45.0})
    assert results["PhenoAge"]["skipped"] == True
    assert results["Extended"]["skipped"] == True
    assert results["KDM"]["skipped"] == True
    assert "need" in results["KDM"]["skip_reason"]


def test_coordinator_runs_phenoage_skips_others():
    c = create_default_coordinator()
    bm = {"albumin": 45.0, "creatinine": 80.0, "glucose": 5.0, "crp": 0.1,
          "lymph_percent": 30.0, "mcv": 90.0, "rdw": 13.0, "alp": 70.0, "wbc": 5.5}
    results = c.run_all(40.0, bm)
    assert results["PhenoAge"]["skipped"] == False
    assert results["KDM"]["skipped"] == True
    # Extended needs >=9 biomarkers, and we have exactly 9, so it should run
    assert results["Extended"]["skipped"] == False


def test_kdm_min_required_threshold():
    c = create_default_coordinator()
    bm_6 = {"albumin": 45.0, "creatinine": 80.0, "crp": 0.1, "alp": 70.0,
            "wbc": 5.5, "tot_cholesterol": 5.2}
    bm_7 = dict(bm_6, uric_acid=300.0)
    r6 = c.run_all(40.0, bm_6)
    r7 = c.run_all(40.0, bm_7)
    assert r6["KDM"]["skipped"] == True
    assert r7["KDM"]["skipped"] == False
