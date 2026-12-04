"""Reports reach readers without developer wording; stored text is untouched."""

from __future__ import annotations

import json
import re
import uuid

from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.models import AnalysisVersion
from app.readers import plain
from tests.conftest import USER_A
from tests.helpers import signed_in

BANNED = re.compile(r"fixture|synthetic|deterministic|insufficient_", re.IGNORECASE)


def _prose(report: dict) -> str:
    text = json.dumps([report["limitations"], report["sections"], report["scenarios"], report["evidence"], report["regime"]])
    # Status values are identifiers; pages format them for display.
    return re.sub(r'"status": "insufficient_[a-z]+"', "", text)


def test_old_wording_is_translated() -> None:
    assert plain("Input bars are synthetic fixtures, delayed, and not licensed market data.") == "Prices are demo data, not live market data."
    assert not BANNED.search(plain("A deterministic report on synthetic fixture bars from fixture-synthetic: insufficient_evidence."))


def test_responses_and_exports_are_plain_while_the_stored_report_is_not_rewritten(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local")
    body = client.post("/v1/analyses", headers={"Idempotency-Key": "plain"}, json={"symbol": "AAPL", "timeframe": "1D", "depth": "deep"}).json()
    assert not BANNED.search(_prose(body["report"]))
    assert not BANNED.search(re.sub(r'"status": "insufficient_[a-z]+"', "", json.dumps([body["sections"], body["evidence"]])))
    export = client.get(f"/v1/analyses/{body['id']}/export.md").text
    assert not BANNED.search(export), BANNED.search(export)
    answer = client.post(f"/v1/analyses/{body['id']}/copilot", json={"question": "What are the risks?"}).json()
    assert not BANNED.search(json.dumps([answer["answer"], answer["disclaimer"], answer["limitations"]]))
    with SessionLocal() as db:
        stored = db.query(AnalysisVersion).filter(AnalysisVersion.analysis_id == uuid.UUID(body["id"])).one()
        assert stored.report["facts"]["source"] == "fixture-synthetic"
        assert any("synthetic fixtures" in item for item in stored.report["limitations"])
