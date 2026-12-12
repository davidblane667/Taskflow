from datetime import timedelta

import pytest

from taskflow.service import MainService
from tests.unit.fakes import FakeRepository


@pytest.fixture
def repo() -> FakeRepository:
    return FakeRepository()


@pytest.fixture
def service(repo: FakeRepository) -> MainService:
    return MainService(repo, timedelta(days=30))
