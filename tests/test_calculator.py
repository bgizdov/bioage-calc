from core.calculator import calculate_phenoage, convert_glucose_mmol_to_mgdl, convert_creatinine_umol_to_mgdl

def test_glucose_conversion():
    result = convert_glucose_mmol_to_mgdl(5.5)
    assert abs(result - 99.1) < 0.1

def test_creatinine_conversion():
    result = convert_creatinine_umol_to_mgdl(88.0)
    assert abs(result - 0.995) < 0.01

def test_phenoage_returns_all_fields():
    result = calculate_phenoage(40.0, {
        "albumin": 45.0, "creatinine": 80.0, "glucose": 5.0, "crp": 0.1,
        "lymph_percent": 30.0, "mcv": 90.0, "rdw": 13.0, "alp": 70.0, "wbc": 5.5
    })
    assert "mortality_risk" in result
    assert "phenoage" in result
    assert "age_acceleration" in result

def test_phenoage_formula_known_input():
    result = calculate_phenoage(40.0, {
        "albumin": 45.0, "creatinine": 80.0, "glucose": 5.0, "crp": 0.1,
        "lymph_percent": 30.0, "mcv": 90.0, "rdw": 13.0, "alp": 70.0, "wbc": 5.5
    })
    assert 0 < result["mortality_risk"] < 1
    assert result["phenoage"] > 0
    assert isinstance(result["age_acceleration"], float)

def test_crp_positive_required():
    result = calculate_phenoage(40.0, {
        "albumin": 45.0, "creatinine": 80.0, "glucose": 5.0, "crp": 0.0,
        "lymph_percent": 30.0, "mcv": 90.0, "rdw": 13.0, "alp": 70.0, "wbc": 5.5
    })
    assert result["mortality_risk"] > 0

def test_overflow_safe():
    result = calculate_phenoage(90.0, {
        "albumin": 10.0, "creatinine": 500.0, "glucose": 30.0, "crp": 5.0,
        "lymph_percent": 5.0, "mcv": 120.0, "rdw": 30.0, "alp": 500.0, "wbc": 30.0
    })
    assert result["mortality_risk"] <= 1.0
    assert result["phenoage"] >= 0


def test_phenoage_model_has_correct_biomarkers():
    from core.biological_age.phenoage import PhenoAgeModel
    model = PhenoAgeModel()
    assert model.name == "PhenoAge"
    assert set(model.required_biomarkers) == {
        "albumin", "creatinine", "glucose", "crp",
        "lymph_percent", "mcv", "rdw", "alp", "wbc"
    }

def test_phenoage_model_calculate():
    from core.biological_age.phenoage import PhenoAgeModel
    model = PhenoAgeModel()
    result = model.calculate(40.0, {
        "albumin": 45.0, "creatinine": 80.0, "glucose": 5.0, "crp": 0.1,
        "lymph_percent": 30.0, "mcv": 90.0, "rdw": 13.0, "alp": 70.0, "wbc": 5.5
    })
    assert "phenoage" in result
    assert "age_acceleration" in result
    assert "mortality_risk" in result

def test_phenoage_model_matches_legacy():
    from core.calculator import calculate_phenoage as legacy
    from core.biological_age.phenoage import PhenoAgeModel
    bm = {"albumin": 45.0, "creatinine": 80.0, "glucose": 5.0, "crp": 0.1,
          "lymph_percent": 30.0, "mcv": 90.0, "rdw": 13.0, "alp": 70.0, "wbc": 5.5}
    model = PhenoAgeModel()
    legacy_result = legacy(40.0, bm)
    model_result = model.calculate(40.0, bm)
    assert abs(legacy_result["phenoage"] - model_result["phenoage"]) < 0.01
