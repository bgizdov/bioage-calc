from abc import ABC, abstractmethod
from typing import Dict, Any, List

class BiologicalAgeModel(ABC):
    name: str
    required_biomarkers: List[str]
    optional_biomarkers: List[str]

    @abstractmethod
    def calculate(self, chronological_age: float, biomarkers: Dict[str, float]) -> Dict[str, Any]:
        pass
