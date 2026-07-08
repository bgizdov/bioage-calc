from phenoage_calc.calculator import calculate_phenoage
from typing import Dict

class PhenoAgeService:
    def calculate(self, chronological_age: float, biomarkers: Dict[str, float]) -> Dict[str, float]:
        return calculate_phenoage(chronological_age, biomarkers)
