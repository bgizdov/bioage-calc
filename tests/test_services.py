import pytest
import os
from core.calculator import calculate_phenoage
from core.db import save_result, get_latest, get_or_init_dob, set_setting, init_db

@pytest.fixture(autouse=True)
def setup_services(monkeypatch):
    import core.db as db_module
    monkeypatch.setattr(db_module, 'DB_PATH', 'test_services.db')
    if os.path.exists('test_services.db'):
        os.remove('test_services.db')
    db_module.init_db()
    yield
    if os.path.exists('test_services.db'):
        os.remove('test_services.db')

def test_phenoage_calculate():
    result = calculate_phenoage(40.0, {
        "albumin": 45.0, "creatinine": 80.0, "glucose": 5.0, "crp": 0.1,
        "lymph_percent": 30.0, "mcv": 90.0, "rdw": 13.0, "alp": 70.0, "wbc": 5.5
    })
    assert "phenoage" in result
    assert "mortality_risk" in result
    assert "age_acceleration" in result

def test_save_and_get():
    bid = {"glucose": 5.5, "creatinine": 88.0, "alp": 70, "wbc": 5.5, "lymph_percent": 30,
           "mcv": 90, "rdw": 13, "albumin": 45.0, "crp": 0.1}
    rid = save_result("test.pdf", "abc123", "2026-06-01", bid, 40.0, 38.5, 0.02, -1.5)
    assert rid > 0
    latest = get_latest()
    assert latest is not None
    assert latest["exam_date"] == "2026-06-01"

def test_same_hash_different_date_allowed():
    bid = {"glucose": 5.5, "creatinine": 88.0, "alp": 70, "wbc": 5.5, "lymph_percent": 30,
           "mcv": 90, "rdw": 13, "albumin": 45.0, "crp": 0.1}
    save_result("a.pdf", "samehash", "2026-06-01", bid, 40.0, 38.5, 0.02, -1.5)
    rid2 = save_result("b.pdf", "samehash", "2026-06-02", bid, 40.0, 38.5, 0.02, -1.5)
    assert rid2 > 0

def test_get_or_init_dob_from_egn():
    parsed = {"egn": "8405020143"}
    dob = get_or_init_dob(parsed)
    assert dob == "1984-05-02"

def test_get_or_init_dob_from_dob_field():
    parsed = {"dob": "1984-05-02"}
    dob = get_or_init_dob(parsed)
    assert dob == "1984-05-02"

def test_get_or_init_dob_from_settings():
    set_setting("date_of_birth", "1990-01-15")
    dob = get_or_init_dob({})
    assert dob == "1990-01-15"
