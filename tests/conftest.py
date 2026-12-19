import os
import tempfile
from pathlib import Path
import pytest

_tmp = tempfile.TemporaryDirectory(prefix='atlas-tests-')
os.environ['DATABASE_URL'] = 'sqlite:///' + str(Path(_tmp.name) / 'test.db')
os.environ['AGENT_MODE'] = 'demo'
from app.db import Base, engine

@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
