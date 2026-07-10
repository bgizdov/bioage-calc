from typing import Dict, Any, List
from .base import BiologicalAgeModel

class BioAgeCoordinator:
    def __init__(self):
        self._models: Dict[str, BiologicalAgeModel] = {}

    def register(self, model: BiologicalAgeModel):
        self._models[model.name] = model

    def run_all(self, chronological_age: float, biomarkers: Dict[str, float]) -> Dict[str, Any]:
        results = {}
        for name, model in self._models.items():
            available = set(biomarkers.keys())
            required = set(model.required_biomarkers)
            missing = required - available
            if missing:
                results[name] = {
                    "skipped": True,
                    "skip_reason": f"missing: {', '.join(sorted(missing))}"
                }
                continue
            try:
                result = model.calculate(chronological_age, biomarkers)
                result.setdefault("skipped", False)
                results[name] = result
            except Exception as e:
                results[name] = {"skipped": True, "skip_reason": str(e)}
        return results

    @property
    def model_names(self) -> List[str]:
        return list(self._models.keys())


def create_default_coordinator() -> BioAgeCoordinator:
    from .phenoage import PhenoAgeModel
    from .kdm import KDMModel
    from .extended import ExtendedModel
    c = BioAgeCoordinator()
    c.register(PhenoAgeModel())
    c.register(KDMModel())
    c.register(ExtendedModel())
    return c
