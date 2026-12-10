import pytest

from erp_agent import seed
from erp_agent.db import connect


@pytest.fixture()
def world(tmp_path):
    db = str(tmp_path / "erp.db")
    manifest = seed.build(db, str(tmp_path / "truth.json"))
    conn = connect(db)
    yield conn, manifest, db
    conn.close()
