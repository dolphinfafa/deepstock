from __future__ import annotations
from itertools import batched
import json
from pathlib import Path
from sqlalchemy import select
from deepstock.data.store import DataStore
from deepstock.web.models import DataVersion, ResearchDataInput, ResearchRun


def _new_version(manifest: dict) -> DataVersion:
    values = {"node": manifest["node"], "market": manifest["market"], "provider": manifest["provider"],
              "source_name": manifest["source_name"], "status": manifest["status"], "data_start": manifest.get("data_start"),
              "data_end": manifest.get("data_end"), "row_count": manifest.get("rows", 0),
              "preview_allowed": bool(manifest.get("preview_allowed")), "details": manifest}
    return DataVersion(id=manifest["id"], **values)


def register_manifest(session, manifest: dict):
    row = session.get(DataVersion, manifest["id"])
    if row is None:
        row = _new_version(manifest)
        session.add(row)
    elif row.details != manifest:
        raise ValueError("Immutable dataset metadata changed")
    return row


def ingest_datasets(session, root: Path):
    """Keep full immutable metadata comparisons, with one lookup per bounded batch."""
    count = 0
    session.flush()
    for paths in batched(DataStore(root).manifests(), 400):
        manifests = [json.loads(path.read_bytes()) for path in paths]
        ids = [m["id"] for m in manifests]
        prior = dict(session.execute(
            select(DataVersion.id, DataVersion.details).where(DataVersion.id.in_(ids))
        ).tuples().all())
        for manifest in manifests:
            key = manifest["id"]
            if key not in prior:
                session.add(_new_version(manifest))
                prior[key] = manifest
            elif prior[key] != manifest:
                raise ValueError("Immutable dataset metadata changed")
            count += 1
        session.flush()
    for run_id, details in session.execute(select(ResearchRun.id, ResearchRun.details)):
        needed = {ref["version"] if isinstance(ref, dict) else ref for ref in details.get("data_versions", [])}
        if not needed:
            continue
        linked = session.scalars(select(ResearchDataInput.version_id).where(ResearchDataInput.run_id == run_id))
        needed.difference_update(linked)
        for version_ids in batched(sorted(needed), 400):
            available = session.scalars(select(DataVersion.id).where(DataVersion.id.in_(version_ids)))
            session.add_all(ResearchDataInput(run_id=run_id, version_id=version) for version in available)
    session.commit()
    return {"local_versions": count}


def payload(row):
    m = row.details
    return {"id": row.id, "node": row.node, "market": row.market, "provider": row.provider, "source_name": row.source_name,
            "status": row.status, "data_start": row.data_start, "data_end": row.data_end, "rows": row.row_count,
            "preview_allowed": row.preview_allowed, "origin": m.get("origin"), "rules": m.get("rules"),
            "raw_sha256": m.get("raw_sha256"), "clean_sha256": m.get("clean_sha256"),
            "quality": m.get("quality", {}), "contract": m.get("contract", {}), "kind": m.get("kind"),
            "imported_at_utc": m.get("imported_at_utc")}
