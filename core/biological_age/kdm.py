from typing import Dict, Any, List
from .base import BiologicalAgeModel


class _KDMReferenceData:
    COEFFICIENTS = {
        "albumin":        (0.098,  40.5,   3.5),
        "alp":            (0.421,  58.2,  18.0),
        "bun":            (0.033,   4.1,   1.8),
        "creatinine":     (0.524,  65.1,  14.0),
        "crp":            (0.009,   0.08,  0.15),
        "hba1c":          (0.022,   5.0,   0.5),
        "sbp":            (0.247, 115.0,  16.0),
        "tot_cholesterol":(0.012,   4.96,  1.0),
        "uric_acid":      (0.015, 280.0,  60.0),
        "wbc":            (0.008,   5.5,   1.5),
    }
    S_D2 = 121.0


class KDMModel(BiologicalAgeModel):
    name = "KDM"
    required_biomarkers = []
    optional_biomarkers = list(_KDMReferenceData.COEFFICIENTS.keys())
    min_required_biomarkers = 7

    def __init__(self):
        self._ref = _KDMReferenceData()

    def calculate(self, chronological_age: float, biomarkers: Dict[str, float]) -> Dict[str, Any]:
        available = sum(1 for b in self.optional_biomarkers if b in biomarkers)
        confidence = available / len(self.optional_biomarkers)
        if available < self.min_required_biomarkers:
            return {
                "skipped": True,
                "skip_reason": f"need ≥{self.min_required_biomarkers} KDM biomarkers, got {available}",
                "confidence": confidence,
            }

        numerator = 0.0
        denominator = 0.0

        for name in self.optional_biomarkers:
            k, q, s = self._ref.COEFFICIENTS[name]
            s2 = s * s
            x = biomarkers.get(name, q + k * chronological_age)
            numerator += (x - q) * (k / s2)
            denominator += (k * k) / s2

        numerator += chronological_age / self._ref.S_D2
        denominator += 1.0 / self._ref.S_D2

        kdm_age = numerator / denominator
        kdm_age = max(kdm_age, 0.0)
        age_acceleration = kdm_age - chronological_age

        return {
            "kdm_age": kdm_age,
            "age_acceleration": age_acceleration,
            "confidence": confidence,
        }
