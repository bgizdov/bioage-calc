from typing import Dict, Any, List
import math
from .base import BiologicalAgeModel


class ExtendedModel(BiologicalAgeModel):
    name = "Extended"
    required_biomarkers = []
    optional_biomarkers = [
        "albumin", "creatinine", "glucose", "crp",
        "lymph_percent", "mcv", "rdw", "alp", "wbc",
        "tot_cholesterol", "hdl", "ldl", "triglycerides",
        "hba1c", "bun", "alt", "uric_acid", "cystatin_c",
        "hemoglobin", "platelets",
    ]
    MAX_CONFIDENCE = len(optional_biomarkers)

    DEFAULTS = {
        "albumin": 45.0, "creatinine": 80.0, "glucose": 5.5,
        "crp": 0.1, "lymph_percent": 30.0, "mcv": 90.0, "rdw": 13.0,
        "alp": 70.0, "wbc": 5.5,
        "tot_cholesterol": 5.2, "hdl": 1.3, "ldl": 3.0,
        "triglycerides": 1.5, "hba1c": 5.2, "bun": 5.0,
        "alt": 25.0, "uric_acid": 300.0, "cystatin_c": 0.9,
        "hemoglobin": 150.0, "platelets": 250.0,
    }

    CORE_COEFFS = {
        "albumin": -0.0336, "creatinine": 0.0095, "glucose": 0.1953,
        "lymph_percent": -0.0120, "mcv": 0.0268,
        "alp": 0.0019, "wbc": 0.0554,
    }

    EXTRA_COEFFS = [
        ("tot_cholesterol", 0.0010),
        ("hdl", -0.0030),
        ("ldl", 0.0010),
        ("triglycerides", 0.0020),
        ("hba1c", 0.0200),
        ("bun", 0.0050),
        ("alt", 0.0010),
        ("uric_acid", 0.0003),
        ("cystatin_c", 0.0500),
        ("hemoglobin", -0.0020),
        ("platelets", 0.0003),
        ("sbp", 0.0030),
    ]

    def calculate(self, chronological_age: float, biomarkers: Dict[str, float]) -> Dict[str, Any]:
        available = sum(1 for b in self.optional_biomarkers if b in biomarkers)
        confidence = available / self.MAX_CONFIDENCE

        if available < 9:
            return {
                "extended_age": None,
                "age_acceleration": None,
                "confidence": confidence,
                "skipped": True,
                "skip_reason": f"need at least 9 biomarkers (have {available})",
            }

        rdw = biomarkers.get("rdw", self.DEFAULTS["rdw"])
        if rdw < 1.0:
            rdw *= 100.0

        crp_raw = biomarkers.get("crp", self.DEFAULTS["crp"])
        if crp_raw <= 0:
            crp_raw = 0.1
        ln_crp = math.log(crp_raw)

        xb = -19.907
        for key, coeff in self.CORE_COEFFS.items():
            xb += biomarkers.get(key, self.DEFAULTS[key]) * coeff
        xb += rdw * 0.3306
        xb += ln_crp * 0.0954

        for key, coeff in self.EXTRA_COEFFS:
            if key in biomarkers:
                xb += biomarkers[key] * coeff

        xb += 0.0804 * chronological_age

        try:
            exp_xb = math.exp(xb)
        except OverflowError:
            exp_xb = float('inf')

        gamma = 0.0076927
        t = 120.0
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

        ext_age = 141.50 + math.log(inner_val) / 0.09165
        ext_age = max(ext_age, 0.0)

        return {
            "extended_age": ext_age,
            "age_acceleration": ext_age - chronological_age,
            "mortality_risk": mortality_risk,
            "confidence": confidence,
            "biomarkers_used": available,
        }
