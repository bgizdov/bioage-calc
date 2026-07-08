import math
from typing import Dict

# Unit conversions constants
GLUCOSE_MMOL_TO_MGDL = 18.0182
CREATININE_UMOL_TO_MGDL_DIVISOR = 88.42

def convert_glucose_mmol_to_mgdl(value_mmol: float) -> float:
    """Converts Glucose from mmol/L to mg/dL."""
    return value_mmol * GLUCOSE_MMOL_TO_MGDL

def convert_creatinine_umol_to_mgdl(value_umol: float) -> float:
    """Converts Creatinine from µmol/L to mg/dL."""
    return value_umol / CREATININE_UMOL_TO_MGDL_DIVISOR

def calculate_phenoage(chronological_age: float, biomarkers: Dict[str, float]) -> Dict[str, float]:
    """
    Calculates biological Phenotypic Age (PhenoAge) and related metrics.
    Biomarkers must be in their standard units:
      - glucose: mg/dL
      - creatinine: mg/dL
      - alp: U/L
      - wbc: 10^3/µL
      - lymph_percent: %
      - mcv: fL
      - rdw: %
      - albumin: g/dL
      - crp: mg/L
    
    Returns a dict with:
      - 'mortality_risk': estimated 10-year mortality risk
      - 'phenoage': calculated biological age
      - 'age_acceleration': difference (phenoage - chronological_age)
    """
    albumin = biomarkers["albumin"]
    creatinine = biomarkers["creatinine"]
    glucose = biomarkers["glucose"]
    crp = biomarkers["crp"]
    lymph_percent = biomarkers["lymph_percent"]
    mcv = biomarkers["mcv"]
    rdw = biomarkers["rdw"]
    alp = biomarkers["alp"]
    wbc = biomarkers["wbc"]
    
    # CRP must be strictly positive for ln(CRP)
    if crp <= 0:
        crp = 0.1  # clamp to a tiny positive number
        
    ln_crp = math.log(crp)
    
    # 1. Calculate xb (linear predictor)
    xb = (
        -19.907
        - 0.0336 * albumin
        + 0.0095 * creatinine
        + 0.0195 * glucose
        + 0.0954 * ln_crp
        - 0.0120 * lymph_percent
        + 0.0268 * mcv
        + 0.3356 * rdw
        + 0.00188 * alp
        + 0.0554 * wbc
        + 0.0804 * chronological_age
    )
    
    # 2. Calculate 10-Year Mortality Risk (M)
    # Gompertz model parameters
    gamma = 0.0076927
    t = 120.0  # 10 years in months
    
    # Avoid overflow in exp(xb)
    try:
        exp_xb = math.exp(xb)
    except OverflowError:
        exp_xb = float('inf')
        
    # Calculate M safely
    try:
        factor = (math.exp(t * gamma) - 1) / gamma
        # Clamp exp_xb * factor to avoid overflow in exp(...)
        exponent = min(exp_xb * factor, 700.0)
        one_minus_M = math.exp(-exponent)
    except OverflowError:
        one_minus_M = 0.0
        
    # Ensure one_minus_M is in a valid range to prevent log domain errors
    one_minus_M = max(min(one_minus_M, 1.0 - 1e-15), 1e-15)
    mortality_risk = 1.0 - one_minus_M
    
    # 3. Calculate Phenotypic Age (P) using corrected PhenoAge2
    # P = 141.50 + ln(-0.00553 * ln(1 - M)) / 0.09165
    ln_one_minus_M = math.log(one_minus_M)
    inner_val = -0.00553 * ln_one_minus_M
    
    # Ensure inner_val is positive for the outer log
    inner_val = max(inner_val, 1e-15)
    
    phenoage = 141.50 + math.log(inner_val) / 0.09165
    age_acceleration = phenoage - chronological_age
    
    return {
        "mortality_risk": mortality_risk,
        "phenoage": phenoage,
        "age_acceleration": age_acceleration
    }
