"""Project-wide test configuration.

Isolates the ``PEL_LIVE`` and ``PEL_MODEL_ID`` environment variables so a test that temporarily sets
``PEL_LIVE=1`` (or loads a ``.env`` file with ``PEL_LIVE=1``) cannot affect the next test in the run.
Without this guard, ``tests/test_live.py::test_load_env_sets_missing_values`` leaks the variables.
"""

import os
from collections.abc import Generator

import pytest

_GUARDED = ("PEL_LIVE", "PEL_MODEL_ID", "PEL_SMALL_MODEL_ID")


@pytest.fixture(autouse=True)
def _isolate_pel_env() -> Generator[None, None, None]:
    """Save and restore PEL_* vars around every test."""
    snapshot = {k: os.environ.get(k) for k in _GUARDED}
    yield
    for key, value in snapshot.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
