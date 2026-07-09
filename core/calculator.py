import math
from datetime import date
from typing import Dict

GLUCOSE_MMOL_TO_MGDL = 18.0182
CREATININE_UMOL_TO_MGDL_DIVISOR = 88.42

def convert_glucose_mmol_to_mgdl(value_mmol: float) -> float:
    return value_mmol * GLUCOSE_MMOL_TO_MGDL

def convert_creatinine_umol_to_mgdl(value_umol: float) -> float:
    return value_umol / CREATININE_UMOL_TO_MGDL_DIVISOR

def expected_death_age(biomarkers: Dict[str, float]) -> float:
    gamma = 0.0076927
    t = 120.0
    linear = (
        -19.907
        - 0.0336 * biomarkers["albumin"]
        + 0.0095 * biomarkers["creatinine"]
        + 0.1953 * biomarkers["glucose"]
        + 0.0954 * math.log(max(biomarkers["crp"], 0.1))
        - 0.0120 * biomarkers["lymph_percent"]
        + 0.0268 * biomarkers["mcv"]
        + 0.3306 * biomarkers["rdw"]
        + 0.0019 * biomarkers["alp"]
        + 0.0554 * biomarkers["wbc"]
    )
    k = (math.exp(t * gamma) - 1) / gamma
    age = (math.log(math.log(2) / k) - linear) / 0.0804
    return max(age, 0.0)

def calculate_phenoage(chronological_age: float, biomarkers: Dict[str, float]) -> Dict[str, float]:
    albumin = biomarkers["albumin"]
    creatinine = biomarkers["creatinine"]
    glucose = biomarkers["glucose"]
    crp = biomarkers["crp"]
    lymph_percent = biomarkers["lymph_percent"]
    mcv = biomarkers["mcv"]
    rdw = biomarkers["rdw"]
    if rdw < 1.0:
        rdw *= 100.0
    alp = biomarkers["alp"]
    wbc = biomarkers["wbc"]

    if crp <= 0:
        crp = 0.1

    ln_crp = math.log(crp)

    xb = (
        -19.907
        - 0.0336 * albumin
        + 0.0095 * creatinine
        + 0.1953 * glucose
        + 0.0954 * ln_crp
        - 0.0120 * lymph_percent
        + 0.0268 * mcv
        + 0.3306 * rdw
        + 0.0019 * alp
        + 0.0554 * wbc
        + 0.0804 * chronological_age
    )

    gamma = 0.0076927
    t = 120.0

    try:
        exp_xb = math.exp(xb)
    except OverflowError:
        exp_xb = float('inf')

    try:
        factor = (math.exp(t * gamma) - 1) / gamma
        exponent = min(exp_xb * factor, 700.0)
        one_minus_M = math.exp(-exponent)
    except OverflowError:
        one_minus_M = 0.0

    one_minus_M = max(min(one_minus_M, 1.0 - 1e-15), 1e-15)
    mortality_risk = 1.0 - one_minus_M

    ln_one_minus_M = math.log(one_minus_M)
    inner_val = -0.00553 * ln_one_minus_M
    inner_val = max(inner_val, 1e-15)

    phenoage = 141.50 + math.log(inner_val) / 0.09165
    phenoage = max(phenoage, 0.0)
    age_acceleration = phenoage - chronological_age

    return {
        "mortality_risk": mortality_risk,
        "phenoage": phenoage,
        "age_acceleration": age_acceleration
    }

def calculate_age_at(dob: str, target_date: str) -> float:
    birth = date.fromisoformat(dob)
    target = date.fromisoformat(target_date)
    years = target.year - birth.year
    if (target.month, target.day) < (birth.month, birth.day):
        years -= 1
    last_birthday = birth.replace(year=target.year if (target.month, target.day) >= (birth.month, birth.day) else target.year - 1)
    next_birthday = last_birthday.replace(year=last_birthday.year + 1)
    fraction = (target - last_birthday).days / (next_birthday - last_birthday).days
    return round(years + fraction, 4)
