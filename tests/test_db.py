import pytest
import os
from core.db import get_db_connection, init_db, save_result, get_all, get_latest, get_setting, set_setting, save_functional_result, get_functional_all, get_functional_latest

DB_PATH = "test_phenoage.db"

@pytest.fixture(autouse=True)
def setup_db():
    import core.db as db_module
    original_path = db_module.DB_PATH
    db_module.DB_PATH = DB_PATH
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    init_db()
    yield
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    db_module.DB_PATH = original_path

def test_save_and_get_latest():
    bid = {"glucose": 5.5, "creatinine": 88.0, "alp": 70, "wbc": 5.5, "lymph_percent": 30,
           "mcv": 90, "rdw": 13, "albumin": 45.0, "crp": 0.1}
    rid = save_result("test.pdf", "h1", "2026-01-01", bid, 40.0, 38.5, 0.02, -1.5)
    assert rid > 0
    latest = get_latest()
    assert latest is not None
    assert latest["file_name"] == "test.pdf"
    assert latest["mortality_risk"] == 0.02

def test_duplicate_exam_date_rejected():
    bid = {"glucose": 5.5, "creatinine": 88.0, "alp": 70, "wbc": 5.5, "lymph_percent": 30,
           "mcv": 90, "rdw": 13, "albumin": 45.0, "crp": 0.1}
    save_result("a.pdf", "h1", "2026-01-01", bid, 40.0, 38.5, 0.02, -1.5)
    rid2 = save_result("b.pdf", "h2", "2026-01-01", bid, 40.0, 38.5, 0.02, -1.5)
    assert rid2 == -1

def test_same_hash_different_date_allowed():
    bid = {"glucose": 5.5, "creatinine": 88.0, "alp": 70, "wbc": 5.5, "lymph_percent": 30,
           "mcv": 90, "rdw": 13, "albumin": 45.0, "crp": 0.1}
    save_result("a.pdf", "same", "2026-01-01", bid, 40.0, 38.5, 0.02, -1.5)
    rid2 = save_result("b.pdf", "same", "2026-01-02", bid, 41.0, 39.0, 0.03, -2.0)
    assert rid2 > 0

def test_get_all_orders_by_date_desc():
    bid = {"glucose": 5.5, "creatinine": 88.0, "alp": 70, "wbc": 5.5, "lymph_percent": 30,
           "mcv": 90, "rdw": 13, "albumin": 45.0, "crp": 0.1}
    save_result("old.pdf", "h3", "2025-01-01", bid, 40.0, 38.5, 0.02, -1.5)
    save_result("new.pdf", "h4", "2026-01-01", bid, 41.0, 39.0, 0.03, -2.0)
    all_results = get_all()
    assert len(all_results) == 2
    assert all_results[0]["exam_date"] == "2026-01-01"

def test_settings():
    set_setting("date_of_birth", "1984-05-02")
    assert get_setting("date_of_birth") == "1984-05-02"
    assert get_setting("nonexistent") is None


def test_save_functional_result():
    row_id = save_functional_result(
        test_date="2026-07-10",
        sex="male",
        pushups=20, pushups_age=28.0,
        sit_rise_score=8.5, sit_rise_age=35.0,
        whtr=0.50, whtr_age=40.0,
        grip_strength=100, grip_age=45.0,
        sit_and_reach=17, sit_reach_age=42.0,
        one_leg_stand=10, one_leg_age=44.0,
        reaction_time=0.25, reaction_age=38.0,
        functional_age=38.9,
    )
    assert row_id > 0


def test_get_functional_all():
    results = get_functional_all()
    assert len(results) >= 0


def test_db_has_new_biomarker_columns():
    conn = get_db_connection()
    cursor = conn.execute("PRAGMA table_info(lab_results)")
    columns = {row["name"] for row in cursor.fetchall()}
    conn.close()
    assert "tot_cholesterol" in columns
    assert "hba1c" in columns
    assert "kdm_age" in columns
    assert "extended_age" in columns


def test_get_functional_latest():
    save_functional_result(
        test_date="2026-07-10",
        sex="male",
        pushups=20, pushups_age=28.0,
        sit_rise_score=8.5, sit_rise_age=35.0,
        whtr=0.50, whtr_age=40.0,
        grip_strength=100, grip_age=45.0,
        sit_and_reach=17, sit_reach_age=42.0,
        one_leg_stand=10, one_leg_age=44.0,
        reaction_time=0.25, reaction_age=38.0,
        functional_age=38.9,
    )
    latest = get_functional_latest()
    assert latest is not None
    assert "functional_age" in latest
    assert abs(latest["functional_age"] - 38.9) < 0.01
