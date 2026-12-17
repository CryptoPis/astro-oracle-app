"""Shared for the whole suite."""
import sys

import pytest

_real = {}


@pytest.fixture(autouse=True)
def _outside_the_newyear_season(monkeypatch):
    """The New Year season (20 Dec .. 14 Jan) doubles an invite's coins: every test runs outside it unless it moves the
    clock itself and asks for the real rule (tests/test_newyear.py: `real_season`)."""
    economy = sys.modules.get("app.services.economy")
    if economy is None:   # a test that never loads the app (it would need the test settings first)
        yield
        return
    _real.setdefault("newyear_on", economy.newyear_on)
    monkeypatch.setattr(economy, "newyear_on", lambda: False)
    yield


@pytest.fixture
def real_season(monkeypatch):
    from app.services import economy
    monkeypatch.setattr(economy, "newyear_on", _real["newyear_on"])
