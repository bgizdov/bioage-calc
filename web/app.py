import os
import tempfile
from datetime import datetime, date
from fastapi import FastAPI, Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from contextlib import asynccontextmanager

from core.db import init_db, get_setting, set_setting, get_or_init_dob, save_result, get_all, get_latest, save_functional_result, get_functional_all, get_functional_latest
from core.pdf_parser import parse_pdf_results
from core.calculator import calculate_phenoage, calculate_age_at
from core.functional_age import calculate_functional_age
from core.biological_age.coordinator import create_default_coordinator

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="PhenoAge Calculator", lifespan=lifespan)
templates = Jinja2Templates(directory="web/templates")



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
    ("tot_cholesterol", "Total Cholesterol (mmol/L)", 5.2),
    ("hdl", "HDL (mmol/L)", 1.3),
    ("ldl", "LDL (mmol/L)", 3.0),
    ("triglycerides", "Triglycerides (mmol/L)", 1.5),
    ("hba1c", "HbA1c (%)", 5.2),
    ("bun", "BUN (mmol/L)", 5.0),
    ("alt", "ALT (U/L)", 25.0),
    ("uric_acid", "Uric Acid (umol/L)", 300.0),
    ("cystatin_c", "Cystatin C (mg/L)", 0.9),
    ("hemoglobin", "Hemoglobin (g/L)", 150.0),
    ("platelets", "Platelets (10³/µL)", 250.0),
]

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    dob = get_setting("date_of_birth")
    latest = get_latest()
    current_phenoage = None
    if latest and dob:
        today_str = datetime.today().strftime("%Y-%m-%d")
        today_age = calculate_age_at(dob, today_str)
        current_phenoage = calculate_phenoage(today_age, latest)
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
        dob = get_or_init_dob(parsed)

    chronological_age = None
    if dob and exam_date:
        chronological_age = calculate_age_at(dob, exam_date)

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

    chronological_age = calculate_age_at(dob, exam_date)

    biomarkers = {}
    for key, _, _ in BIOMARKER_FIELDS:
        raw = biomarker_values.get(key, "")
        biomarkers[key] = float(raw) if raw else 0.0

    calc = calculate_phenoage(chronological_age, biomarkers)

    coordinator = create_default_coordinator()
    all_results = coordinator.run_all(chronological_age, biomarkers)

    kdm_res = all_results.get("KDM", {})
    ext_res = all_results.get("Extended", {})
    save_result(
        "web_upload", None, exam_date, biomarkers, chronological_age,
        calc["phenoage"], calc["mortality_risk"], calc["age_acceleration"],
        kdm_age=kdm_res.get("kdm_age") if not kdm_res.get("skipped") else None,
        kdm_acceleration=kdm_res.get("age_acceleration") if not kdm_res.get("skipped") else None,
        extended_age=ext_res.get("extended_age") if not ext_res.get("skipped") and ext_res.get("extended_age") is not None else None,
        extended_acceleration=ext_res.get("age_acceleration") if not ext_res.get("skipped") and ext_res.get("extended_age") is not None else None,
        extended_confidence=ext_res.get("confidence") if not ext_res.get("skipped") and ext_res.get("extended_age") is not None else None,
    )

    return templates.TemplateResponse(request, "_result_display.html", {
        "phenoage": calc["phenoage"],
        "age_acceleration": calc["age_acceleration"],
        "mortality_risk": calc["mortality_risk"],
        "chronological_age": chronological_age,
        "exam_date": exam_date,
        "all_results": all_results,
    })

@app.get("/history", response_class=HTMLResponse)
async def history(request: Request):
    results = get_all()
    dob = get_setting("date_of_birth")
    current = None
    if results and dob:
        today_str = datetime.today().strftime("%Y-%m-%d")
        today_age = calculate_age_at(dob, today_str)
        current = calculate_phenoage(today_age, results[0])
        current["today_age"] = round(today_age, 2)

    chart_results = list(reversed(results)) if results else []

    today = datetime.today()
    today_str = today.strftime("%Y-%m-%d")

    def add_years(d, years):
        try:
            return d.replace(year=d.year + years)
        except ValueError:
            return d.replace(year=d.year + years, day=28)

    ref_today = today_str
    ref_plus_10 = add_years(today, 10).strftime("%Y-%m-%d")
    ref_plus_20 = add_years(today, 20).strftime("%Y-%m-%d")

    projected_ages = None
    if dob and results:
        today_age = calculate_age_at(dob, today_str)
        latest_accel = results[0]["age_acceleration"]
        projected_ages = {
            "chron": [
                round(today_age, 2),
                round(today_age + 10, 2),
                round(today_age + 20, 2),
            ],
            "pheno": [
                round(today_age + latest_accel, 2),
                round(today_age + 10 + latest_accel, 2),
                round(today_age + 20 + latest_accel, 2),
            ],
        }

    return templates.TemplateResponse(request, "history.html", {
        "results": results,
        "chart_results": chart_results,
        "dob": dob,
        "current": current,
        "ref_today": ref_today,
        "ref_plus_10": ref_plus_10,
        "ref_plus_20": ref_plus_20,
        "projected_ages": projected_ages,
    })


@app.get("/functional-age", response_class=HTMLResponse)
async def functional_age_form(request: Request):
    today = datetime.today().strftime("%Y-%m-%d")
    latest = get_functional_latest()
    return templates.TemplateResponse(request, "functional_age.html", {
        "today": today,
        "latest": latest,
    })


@app.post("/functional-age/calculate", response_class=HTMLResponse)
async def functional_age_calculate(
    request: Request,
    sex: str = Form(...),
    test_date: str = Form(...),
    pushups: float = Form(...),
    sit_rise: float = Form(...),
    whtr: float = Form(...),
    grip_strength: float = Form(...),
    sit_and_reach: float = Form(...),
    one_leg_stand: float = Form(...),
    reaction_time: float = Form(...),
    unit_system: str = Form("metric"),
):
    test_values = {
        "pushups": pushups,
        "sit_rise": sit_rise,
        "whtr": whtr,
        "grip_strength": grip_strength,
        "sit_and_reach": sit_and_reach,
        "one_leg_stand": one_leg_stand,
        "reaction_time": reaction_time,
    }
    result = calculate_functional_age(test_values, sex, unit_system)

    save_functional_result(
        test_date, sex,
        pushups=int(pushups), pushups_age=result["pushups"]["test_age"],
        sit_rise_score=sit_rise, sit_rise_age=result["sit_rise"]["test_age"],
        whtr=whtr, whtr_age=result["whtr"]["test_age"],
        grip_strength=result["grip_strength"]["raw"], grip_age=result["grip_strength"]["test_age"],
        sit_and_reach=result["sit_and_reach"]["raw"], sit_reach_age=result["sit_and_reach"]["test_age"],
        one_leg_stand=one_leg_stand, one_leg_age=result["one_leg_stand"]["test_age"],
        reaction_time=result["reaction_time"]["raw"], reaction_age=result["reaction_time"]["test_age"],
        functional_age=result["functional_age"],
        unit_system=unit_system,
    )

    return templates.TemplateResponse(request, "_functional_result.html", {
        "results": result,
        "functional_age": result["functional_age"],
        "test_count": result["test_count"],
        "test_date": test_date,
        "unit_system": unit_system,
    })


@app.get("/functional-history", response_class=HTMLResponse)
async def functional_history(request: Request):
    results = get_functional_all()
    return templates.TemplateResponse(request, "functional_history.html", {
        "results": results,
    })
