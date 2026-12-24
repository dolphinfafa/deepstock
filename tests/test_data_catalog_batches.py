import json

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session

from deepstock.web.data_catalog import ingest_datasets
from deepstock.web.database import Base
from deepstock.web.models import DataVersion


def test_local_import_fully_compares_every_batch_with_bounded_database_queries(tmp_path):
    store = tmp_path / "artifacts/datasets"
    paths = []
    for i in range(809):
        version = f"{i:064x}"
        row = {"id": version, "node": "deepstock-server", "market": "CN", "provider": "fixture",
               "source_name": "input.json", "status": "blocked", "quality": {"issues": ["gap"]}}
        path = store / version / "manifest.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(row), encoding="utf-8")
        paths.append(path)
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    reads = []

    @event.listens_for(engine, "before_cursor_execute")
    def queries(connection, cursor, statement, parameters, context, executemany):
        if "SELECT" in statement and "data_versions" in statement:
            reads.append(statement)

    with Session(engine, autoflush=False) as db:
        assert ingest_datasets(db, tmp_path) == {"local_versions": 809}
        assert len(reads) == 3
        reads.clear()
        assert ingest_datasets(db, tmp_path) == {"local_versions": 809}
        assert len(reads) == 3
        assert db.scalar(select(func.count()).select_from(DataVersion)) == 809
        for i in (0, 400, 808):
            original = paths[i].read_bytes()
            value = json.loads(original)
            value["quality"]["issues"] = []
            paths[i].write_text(json.dumps(value), encoding="utf-8")
            with pytest.raises(ValueError, match="Immutable"):
                ingest_datasets(db, tmp_path)
            db.rollback()
            assert db.get(DataVersion, value["id"]).details["quality"]["issues"] == ["gap"]
            paths[i].write_bytes(original)
    engine.dispose()
