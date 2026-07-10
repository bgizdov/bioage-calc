from typing import Dict, Any, List
import math
from .base import BiologicalAgeModel

class PhenoAgeModel(BiologicalAgeModel):
    name = "PhenoAge"
    required_biomarkers = ["albumin", "creatinine", "glucose", "crp",
                           "lymph_percent", "mcv", "rdw", "alp", "wbc"]
    optional_biomarkers = []

    def calculate(self, chronological_age: float, biomarkers: Dict[str, float]) -> Dict[str, Any]:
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

        gamma = 0.0076927
        t = 120.0

        xb = (
            -19.907
            - 0.0336 * albumin
            + 0.0095 * creatinine
            + 0.1953 * glucose
            + 0.0954 * math.log(crp)
            - 0.0120 * lymph_percent
            + 0.0268 * mcv
            + 0.3306 * rdw
            + 0.0019 * alp
            + 0.0554 * wbc
            + 0.0804 * chronological_age
        )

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
            "phenoage": phenoage,
            "age_acceleration": age_acceleration,
            "mortality_risk": mortality_risk,
        }

    def expected_death_age(self, biomarkers: Dict[str, float]) -> float:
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
