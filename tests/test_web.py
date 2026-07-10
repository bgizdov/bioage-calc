import pytest
import os
from fastapi.testclient import TestClient
from web.app import app

DB_PATH = "test_phenoage_web.db"

@pytest.fixture(autouse=True)
def setup_web_db():
    import core.db as db_module
    original_path = db_module.DB_PATH
    db_module.DB_PATH = DB_PATH
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    db_module.init_db()
    yield
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    db_module.DB_PATH = original_path

client = TestClient(app)

def test_home_page():
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]

def test_history_page_no_data():
    response = client.get("/history")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]

def test_history_page_with_data():
    from core.db import save_result
    bid = {"glucose": 5.5, "creatinine": 88.0, "alp": 70, "wbc": 5.5, "lymph_percent": 30,
           "mcv": 90, "rdw": 13, "albumin": 45.0, "crp": 0.1}
    save_result("test.pdf", "h1", "2026-06-01", bid, 40.0, 42.5, 0.02, 2.5)
    response = client.get("/history")
    assert response.status_code == 200
    assert "42.50" in response.text

def test_upload_pdf(monkeypatch):
    monkeypatch.setattr("web.app.parse_pdf_results", lambda x: {
        "patient_name": "Test Patient",
        "exam_date": "2026-07-01",
        "biomarkers": {"glucose": 5.5, "creatinine": 88.0, "alp": 70, "wbc": 5.5,
                       "lymph_percent": 30, "mcv": 90, "rdw": 13},
        "egn": "8405020143"
    })
    response = client.post("/upload", files={"file": ("test.pdf", b"%PDF-1.4 fake content", "application/pdf")})
    assert response.status_code == 200
    assert "Test Patient" in response.text


def test_functional_age_page():
    response = client.get("/functional-age")
    assert response.status_code == 200
    assert "Functional Age" in response.text


def test_functional_age_calculate():
    response = client.post("/functional-age/calculate", data={
        "sex": "male",
        "test_date": "2026-07-10",
        "pushups": 20,
        "sit_rise": 8.5,
        "whtr": 0.50,
        "grip_strength": 100,
        "sit_and_reach": 17,
        "one_leg_stand": 10,
        "reaction_time": 0.25,
    })
    assert response.status_code == 200
    assert "Functional Age" in response.text or "40" in response.text
