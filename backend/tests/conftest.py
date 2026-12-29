import pytest
from shared import NOW

from ideagrill.config import Settings
from ideagrill.ctx import Ctx
from ideagrill.store import Store


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "runs.db")


@pytest.fixture
def make_ctx(store):
    def make(ai, **settings):
        return Ctx(store=store, ai=ai, settings=Settings(**settings), mode="fake", now=lambda: NOW)

    return make
