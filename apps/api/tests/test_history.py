"""M6 history, notes, versioning, comparison, and export contract tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import USER_A, USER_B
from tests.helpers import signed_in

def _run(client: TestClient, key: str, symbol: str = "AAPL", timeframe: str = "1D", depth: str = "deep"):
    return client.post(
        "/v1/analyses",
        headers={"Idempotency-Key": key},
        json={"symbol": symbol, "timeframe": timeframe, "depth": depth},
    )

def test_history_filters_search_and_cursor_are_user_scoped(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    first = _run(client, "hist-a", symbol="AAPL", timeframe="1D", depth="deep")
    second = _run(client, "hist-b", symbol="MSFT", timeframe="4H", depth="basic")
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    renamed = client.patch(f"/v1/analyses/{first.json()['id']}", json={"title": "Apple earnings lane"})
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["title"] == "Apple earnings lane"

    search = client.get("/v1/analyses", params={"q": "earnings"}).json()
    assert search["total"] == 1
    assert search["items"][0]["id"] == first.json()["id"]
    assert search["items"][0]["title"] == "Apple earnings lane"

    by_symbol = client.get("/v1/analyses", params={"symbol": "msft", "timeframe": "4H", "depth": "basic"}).json()
    assert by_symbol["total"] == 1
    assert by_symbol["items"][0]["symbol"] == "MSFT"
    assert by_symbol["items"][0]["latestVersion"] == 1

    page_one = client.get("/v1/analyses", params={"limit": 1}).json()
    assert page_one["total"] == 2
    assert page_one["nextCursor"]
    page_two = client.get("/v1/analyses", params={"limit": 1, "cursor": page_one["nextCursor"]}).json()
    assert len(page_two["items"]) == 1
    assert page_two["total"] == 2
    assert page_two["items"][0]["id"] != page_one["items"][0]["id"]

    unsigned = TestClient(client.app)
    assert unsigned.get("/v1/analyses").status_code == 401

    signed_in(client, USER_B, "b@test.ledgerline.local", plan="free")
    other = client.get("/v1/analyses").json()
    assert other["total"] == 0
    assert client.patch(f"/v1/analyses/{first.json()['id']}", json={"title": "Stolen"}).status_code == 404

def test_notes_are_versioned_persisted_and_owner_scoped(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    created = _run(client, "note-a")
    assert created.status_code == 201, created.text
    analysis_id = created.json()["id"]

    note = client.post(f"/v1/analyses/{analysis_id}/notes", json={"body": "  Watch   the volume shelf  "})
    assert note.status_code == 201, note.text
    assert note.json()["body"] == "Watch the volume shelf"
    assert note.json()["version"] == 1

    listed = client.get(f"/v1/analyses/{analysis_id}/notes")
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 1
    detail = client.get(f"/v1/analyses/{analysis_id}").json()
    assert detail["notes"][0]["body"] == "Watch the volume shelf"

    signed_in(client, USER_B, "b@test.ledgerline.local", plan="free")
    assert client.get(f"/v1/analyses/{analysis_id}/notes").status_code == 404
    assert client.post(f"/v1/analyses/{analysis_id}/notes", json={"body": "Intrude"}).status_code == 404

def test_soft_delete_hides_restore_returns_and_keeps_authz(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    created = _run(client, "del-a")
    assert created.status_code == 201, created.text
    analysis_id = created.json()["id"]

    deleted = client.delete(f"/v1/analyses/{analysis_id}")
    assert deleted.status_code == 200, deleted.text
    assert deleted.json()["deletedAt"]
    assert client.get(f"/v1/analyses/{analysis_id}").status_code == 404
    hidden = client.get("/v1/analyses").json()
    assert hidden["total"] == 0
    visible = client.get("/v1/analyses", params={"includeDeleted": True}).json()
    assert visible["total"] == 1
    assert visible["items"][0]["deletedAt"]

    signed_in(client, USER_B, "b@test.ledgerline.local", plan="free")
    assert client.post(f"/v1/analyses/{analysis_id}/restore").status_code == 404
    assert client.delete(f"/v1/analyses/{analysis_id}").status_code == 404

    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    restored = client.post(f"/v1/analyses/{analysis_id}/restore")
    assert restored.status_code == 200, restored.text
    assert restored.json()["deletedAt"] is None
    assert client.get(f"/v1/analyses/{analysis_id}").status_code == 200

def test_regeneration_appends_immutable_version_and_charges_once(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    created = _run(client, "regen-a")
    assert created.status_code == 201, created.text
    original = created.json()
    analysis_id = original["id"]

    regenerated = client.post(
        f"/v1/analyses/{analysis_id}/regenerate",
        headers={"Idempotency-Key": "regen-key-1"},
        json={"timeframe": "4H", "depth": "basic"},
    )
    assert regenerated.status_code == 200, regenerated.text
    body = regenerated.json()
    assert body["id"] == analysis_id
    assert body["timeframe"] == "4H"
    assert body["depth"] == "basic"
    assert [row["version"] for row in body["versions"]] == [2, 1]
    assert body["creditsCharged"] == 4

    old = client.get(f"/v1/analyses/{analysis_id}").json()
    assert old["versions"][-1]["version"] == 1
    assert old["versions"][-1]["timeframe"] == "1D"

    replay = client.post(
        f"/v1/analyses/{analysis_id}/regenerate",
        headers={"Idempotency-Key": "regen-key-1"},
        json={"timeframe": "4H", "depth": "basic"},
    )
    assert replay.status_code == 200
    assert replay.json()["idempotentReplay"] is True
    assert replay.json()["versions"][0]["version"] == 2
    usage = client.get("/v1/usage").json()
    assert usage["creditsUsed"] == 4

    compared = client.get(f"/v1/analyses/{analysis_id}/compare", params={"from": 1, "to": 2})
    assert compared.status_code == 200, compared.text
    diff = compared.json()
    assert diff["fromVersion"] == 1 and diff["toVersion"] == 2
    assert diff["changed"] is True
    assert diff["sections"]

    signed_in(client, USER_B, "b@test.ledgerline.local", plan="free")
    assert client.get(f"/v1/analyses/{analysis_id}/compare", params={"from": 1, "to": 2}).status_code == 404

def test_export_is_gated_by_entitlement_and_contains_honest_labels(client: TestClient) -> None:
    signed_in(client, USER_A, "a@test.ledgerline.local", plan="pro")
    created = _run(client, "export-a")
    assert created.status_code == 201, created.text
    analysis_id = created.json()["id"]
    response = client.get(f"/v1/analyses/{analysis_id}/export.md")
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/markdown")
    assert "attachment" in response.headers["content-disposition"]
    markdown = response.text
    assert "Demo data, not live market data" in markdown
    assert "No target" in markdown
    assert "AAPL" in markdown
    assert "## Sections" in markdown

    signed_in(client, USER_B, "b@test.ledgerline.local", plan="free")
    free = _run(client, "export-free", depth="basic")
    assert free.status_code == 201
    assert client.get(f"/v1/analyses/{free.json()['id']}/export.md").status_code == 403
