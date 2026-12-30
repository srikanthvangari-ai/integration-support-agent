import pytest

from app import settings
from app.knowledge import Runbooks
from app.main import Service
from app.models import FixedPlan
from app.people import People
from app.scenarios import SCENARIOS
from app.store import Store
from app.systems import Simulated


@pytest.fixture(scope="session")
def runbooks():
    return Runbooks(settings.ROOT / "runbooks")


@pytest.fixture
def service(tmp_path, runbooks):
    store = Store(tmp_path / "test.db")
    systems = Simulated(store)
    systems.reset({})
    return Service(store, systems, runbooks, FixedPlan(), People())


@pytest.fixture
def broken(service):
    """Break the landscape in the way of one scenario."""
    def apply(name: str):
        scenario = next(s for s in SCENARIOS if s.id == name)
        service.systems.reset(scenario.faults)
        return scenario
    return apply
