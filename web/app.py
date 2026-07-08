import os
import tempfile
from datetime import datetime, date
from fastapi import FastAPI, Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from contextlib import asynccontextmanager

from phenoage_calc.db import init_db, get_setting, set_setting
from phenoage_calc.pdf_parser import parse_pdf_results
from services.lab_service import LabService
from services.phenoage_service import PhenoAgeService

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="PhenoAge Calculator", lifespan=lifespan)
templates = Jinja2Templates(directory="web/templates")

lab_service = LabService()
phenoage_svc = PhenoAgeService()

BIOMARKER_FIELDS = [
    ("albumin", "Albumin (g/L)", 45.0),
    ("creatinine", "Creatinine (umol/L)", 80.0),
    ("glucose", "Glucose (mmol/L)", 5.5),
    ("crp", "CRP (mg/dL)", 0.1),
    ("lymph_percent", "Lymphocyte %", 30.0),
    ("mcv", "MCV (fL)", 90.0),
    ("rdw", "RDW (%)", 13.0),
    ("alp", "ALP (U/L)", 70.0),
    ("wbc", "WBC (10³/µL)", 5.5),
]

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    dob = get_setting("date_of_birth")
    latest = lab_service.get_latest()
    current_phenoage = None
    if latest and dob:
        today_str = datetime.today().strftime("%Y-%m-%d")
        today_age = lab_service.calculate_age_at(dob, today_str)
        current_phenoage = phenoage_svc.calculate(today_age, latest)
        current_phenoage["today_age"] = round(today_age, 2)
    return templates.TemplateResponse(request, "index.html", {
        "dob": dob,
        "current": current_phenoage,
        "biomarker_fields": BIOMARKER_FIELDS,
    })

@app.post("/upload", response_class=HTMLResponse)
async def upload_pdf(request: Request, file: UploadFile = File(...)):
    if not file.filename.endswith(".pdf"):
        return HTMLResponse("<div class='error'>Only PDF files accepted.</div>", status_code=400)

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    try:
        parsed = parse_pdf_results(tmp_path)
    finally:
        os.unlink(tmp_path)

    if not parsed:
        return HTMLResponse("<div class='error'>Could not parse PDF.</div>", status_code=400)

    biomarkers = parsed.get("biomarkers", {})
    exam_date = parsed.get("exam_date") or datetime.today().strftime("%Y-%m-%d")
    patient_name = parsed.get("patient_name") or "Unknown"

    # Resolve DOB
    dob = get_setting("date_of_birth")
    if not dob:
        dob = lab_service.get_or_init_dob(parsed)

    chronological_age = None
    if dob and exam_date:
        chronological_age = lab_service.calculate_age_at(dob, exam_date)

    return templates.TemplateResponse(request, "_result.html", {
        "patient_name": patient_name,
        "exam_date": exam_date,
        "parsed_biomarkers": biomarkers,
        "biomarker_fields": BIOMARKER_FIELDS,
        "chronological_age": chronological_age,
        "dob": dob,
        "has_dob": dob is not None,
    })

@app.post("/calculate", response_class=HTMLResponse)
async def calculate_result(
    request: Request,
    exam_date: str = Form(...),
    dob_value: str = Form(None),
    **biomarker_values
):
    dob = get_setting("date_of_birth") or dob_value
    if dob and not get_setting("date_of_birth"):
        try:
            date.fromisoformat(dob)
            set_setting("date_of_birth", dob)
        except ValueError:
            return HTMLResponse("<div class='error'>Invalid date format. Use YYYY-MM-DD.</div>", status_code=400)

    if not dob:
        return HTMLResponse("<div class='error'>Date of birth is required.</div>", status_code=400)

    chronological_age = lab_service.calculate_age_at(dob, exam_date)

    biomarkers = {}
    for key, _, _ in BIOMARKER_FIELDS:
        raw = biomarker_values.get(key, "")
        biomarkers[key] = float(raw) if raw else 0.0

    calc = phenoage_svc.calculate(chronological_age, biomarkers)

    # Save
    lab_service.save(
        "web_upload", None, exam_date, biomarkers, chronological_age,
        calc["phenoage"], calc["mortality_risk"], calc["age_acceleration"]
    )

    return templates.TemplateResponse(request, "_result_display.html", {
        "phenoage": calc["phenoage"],
        "age_acceleration": calc["age_acceleration"],
        "mortality_risk": calc["mortality_risk"],
        "chronological_age": chronological_age,
        "exam_date": exam_date,
    })

@app.get("/history", response_class=HTMLResponse)
async def history(request: Request):
    results = lab_service.get_all()
    dob = get_setting("date_of_birth")
    current = None
    if results and dob:
        today_str = datetime.today().strftime("%Y-%m-%d")
        today_age = lab_service.calculate_age_at(dob, today_str)
        current = phenoage_svc.calculate(today_age, results[0])
        current["today_age"] = round(today_age, 2)
    return templates.TemplateResponse(request, "history.html", {
        "results": results,
        "dob": dob,
        "current": current,
    })
