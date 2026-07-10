from core.biological_age.extended import ExtendedModel


def test_extended_model_accepts_any_biomarkers():
    model = ExtendedModel()
    assert model.name == "Extended"
    assert len(model.optional_biomarkers) > 0


def test_extended_runs_with_minimal_set():
    model = ExtendedModel()
    bm = {"albumin": 45.0, "creatinine": 80.0, "glucose": 5.0, "crp": 0.1,
          "lymph_percent": 30.0, "mcv": 90.0, "rdw": 13.0, "alp": 70.0, "wbc": 5.5}
    result = model.calculate(40.0, bm)
    assert "extended_age" in result
    assert "age_acceleration" in result
    assert "confidence" in result
    assert 0 < result["confidence"] <= 1.0


def test_extended_more_biomarkers_higher_confidence():
    model = ExtendedModel()
    base = {"albumin": 45.0, "creatinine": 80.0, "glucose": 5.0, "crp": 0.1,
            "lymph_percent": 30.0, "mcv": 90.0, "rdw": 13.0, "alp": 70.0, "wbc": 5.5}
    extra = {**base, "tot_cholesterol": 5.2, "hdl": 1.3, "ldl": 3.1, "triglycerides": 1.5,
             "hba1c": 5.2, "bun": 5.0, "alt": 25.0, "uric_acid": 300.0,
             "cystatin_c": 0.9, "hemoglobin": 150.0, "platelets": 250.0}
    result_min = model.calculate(40.0, base)
    result_full = model.calculate(40.0, extra)
    assert result_full["confidence"] >= result_min["confidence"]
