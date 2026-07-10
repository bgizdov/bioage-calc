from core.biological_age.kdm import KDMModel


def test_kdm_model_has_correct_biomarkers():
    model = KDMModel()
    assert model.name == "KDM"
    assert "albumin" in model.required_biomarkers
    assert "hba1c" in model.required_biomarkers
    assert "tot_cholesterol" in model.required_biomarkers


def test_kdm_returns_reasonable_values():
    model = KDMModel()
    bm = {
        "albumin": 45.0, "alp": 70.0, "bun": 5.0,
        "creatinine": 80.0, "crp": 0.1, "hba1c": 5.2,
        "sbp": 120.0, "tot_cholesterol": 5.2,
        "uric_acid": 300.0, "wbc": 5.5,
    }
    result = model.calculate(40.0, bm)
    assert "kdm_age" in result
    assert "age_acceleration" in result
    assert 0 < result["kdm_age"] < 120


def test_kdm_younger_person_gets_lower_age():
    model = KDMModel()
    bm = {
        "albumin": 48.0, "alp": 50.0, "bun": 4.0,
        "creatinine": 70.0, "crp": 0.05, "hba1c": 4.8,
        "sbp": 110.0, "tot_cholesterol": 4.5,
        "uric_acid": 240.0, "wbc": 4.5,
    }
    result = model.calculate(60.0, bm)
    assert result["kdm_age"] < 65
