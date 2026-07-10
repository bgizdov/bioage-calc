import pytest
from core.biological_age.coordinator import BioAgeCoordinator, create_default_coordinator


def test_coordinator_creates_empty():
    c = create_default_coordinator()
    assert c.model_names == []


def test_coordinator_register_and_run():
    c = BioAgeCoordinator()
    results = c.run_all(40.0, {"albumin": 45.0})
    assert results == {}
