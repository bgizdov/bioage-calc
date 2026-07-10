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

        crp_raw = biomarkers.get("crp", 0.1)
        if crp_raw <= 0:
            crp_raw = 0.1
        ln_crp = math.log(crp_raw)

        rr = 0.0

        def safe(key, coeff, default=0.0):
            return biomarkers.get(key, default) * coeff

        rr += safe("albumin", -0.030)
        rr += safe("creatinine", 0.008)
        rr += safe("glucose", 0.012)
        rr += ln_crp * 0.085
        rr += safe("lymph_percent", -0.010)
        rr += safe("mcv", 0.020)
        rr += safe("rdw", 0.280)
        rr += safe("alp", 0.002)
        rr += safe("wbc", 0.045)

        extra_coeffs = [
            ("tot_cholesterol", 0.003),
            ("hdl", -0.015),
            ("ldl", 0.005),
            ("triglycerides", 0.008),
            ("hba1c", 0.120),
            ("bun", 0.030),
            ("alt", 0.004),
            ("uric_acid", 0.002),
            ("cystatin_c", 0.350),
            ("hemoglobin", -0.010),
            ("platelets", 0.002),
        ]
        for key, coeff in extra_coeffs:
            if key in biomarkers:
                rr += biomarkers[key] * coeff

        rr += 0.075 * chronological_age

        try:
            exp_rr = math.exp(min(rr, 50.0))
        except OverflowError:
            exp_rr = float('inf')

        gamma = 0.0076927
        t = 120.0
        try:
            factor = (math.exp(t * gamma) - 1) / gamma
            exponent = min(exp_rr * factor, 700.0)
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
