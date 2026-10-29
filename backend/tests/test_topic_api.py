# backend/tests/test_topic_api.py
"""Topics API: listing, sources, rename, merge, refresh and cross-user isolation."""

import uuid

from tests.test_topic_pipeline import (
    cells_evolution,
    cells_genetics,
    make_collection,
    status_of,
    upload_pdf,
)

COLLECTIONS = "/api/v1/collections"
DOCUMENTS = "/api/v1/documents"
TOPICS = "/api/v1/topics"


def two_documents(client, headers):
    """a.pdf: Cells (p1-3), Genetics (p3). b.pdf: Cells (p1-2), Evolution (p2)."""
    collection_id = make_collection(client, headers)
    first = upload_pdf(client, headers, collection_id, cells_genetics(), "a.pdf")
    second = upload_pdf(client, headers, collection_id, cells_evolution(), "b.pdf")
    return collection_id, first, second


def topic_ids(client, headers, collection_id) -> dict[str, str]:
    items = client.get(f"{COLLECTIONS}/{collection_id}/topics", headers=headers).json()["items"]
    return {item["name"]: item["id"] for item in items}


def topic_names(client, headers, collection_id) -> list[str]:
    return sorted(topic_ids(client, headers, collection_id))


# ---- Reading ----


def test_list_topics_with_counts(client, alice):
    collection_id, _, _ = two_documents(client, alice)
    body = client.get(f"{COLLECTIONS}/{collection_id}/topics", headers=alice).json()

    assert body["total"] == 3
    assert [item["name"] for item in body["items"]] == ["Cells", "Evolution", "Genetics"]
    counts = {i["name"]: (i["document_count"], i["section_count"]) for i in body["items"]}
    assert counts == {"Cells": (2, 2), "Evolution": (1, 1), "Genetics": (1, 1)}
    assert all(item["is_user_edited"] is False for item in body["items"])


def test_list_topics_is_paginated(client, alice):
    collection_id, _, _ = two_documents(client, alice)
    page = client.get(
        f"{COLLECTIONS}/{collection_id}/topics", params={"limit": 2, "offset": 2}, headers=alice
    ).json()
    assert (page["total"], len(page["items"])) == (3, 1)


def test_get_topic_and_its_sources(client, alice):
    collection_id, _, _ = two_documents(client, alice)
    cells = topic_ids(client, alice, collection_id)["Cells"]

    detail = client.get(f"{TOPICS}/{cells}", headers=alice).json()
    assert (detail["name"], detail["document_count"], detail["section_count"]) == ("Cells", 2, 2)

    sources = client.get(f"{TOPICS}/{cells}/sources", headers=alice).json()
    assert sources["total"] == 2
    assert [
        (s["document_filename"], s["section_title"], s["start_page"], s["end_page"])
        for s in sources["items"]
    ] == [("a.pdf", "Cells", 1, 3), ("b.pdf", "Cells", 1, 2)]

    one = client.get(f"{TOPICS}/{cells}/sources", params={"limit": 1}, headers=alice).json()
    assert (one["total"], len(one["items"])) == (2, 1)


def test_topics_of_one_document(client, alice):
    _, first, _ = two_documents(client, alice)
    found = client.get(f"{DOCUMENTS}/{first}/topics", headers=alice).json()
    assert [(t["topic_name"], t["start_page"], t["end_page"]) for t in found] == [
        ("Cells", 1, 3),
        ("Genetics", 3, 3),
    ]


# ---- Refresh ----


def test_refresh_changes_nothing_when_topics_are_current(client, alice):
    collection_id, _, _ = two_documents(client, alice)
    response = client.post(f"{COLLECTIONS}/{collection_id}/topics/refresh", headers=alice)
    assert response.status_code == 200
    assert response.json() == {"created": 0, "removed": 0, "total": 3}


# ---- Rename ----


def test_rename_marks_the_topic_edited(client, alice):
    collection_id, _, _ = two_documents(client, alice)
    cells = topic_ids(client, alice, collection_id)["Cells"]

    response = client.patch(f"{TOPICS}/{cells}", json={"name": "  Cell Biology "}, headers=alice)

    assert response.status_code == 200
    body = response.json()
    assert (body["name"], body["is_user_edited"], body["document_count"]) == (
        "Cell Biology",
        True,
        2,
    )
    assert topic_names(client, alice, collection_id) == ["Cell Biology", "Evolution", "Genetics"]


def test_rename_survives_refresh_and_reprocessing(client, alice):
    collection_id, first, _ = two_documents(client, alice)
    cells = topic_ids(client, alice, collection_id)["Cells"]
    client.patch(f"{TOPICS}/{cells}", json={"name": "Cell Biology"}, headers=alice)

    assert client.post(f"{DOCUMENTS}/{first}/reprocess", headers=alice).status_code == 202
    assert status_of(client, alice, first)["status"] == "ready"
    client.post(f"{COLLECTIONS}/{collection_id}/topics/refresh", headers=alice)

    assert topic_names(client, alice, collection_id) == ["Cell Biology", "Evolution", "Genetics"]


def test_rename_to_a_name_in_use_is_a_conflict(client, alice):
    collection_id, _, _ = two_documents(client, alice)
    ids = topic_ids(client, alice, collection_id)
    response = client.patch(
        f"{TOPICS}/{ids['Evolution']}", 
        json={"name": "genetics"}, 
        headers=alice
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "topic_name_taken"
    assert topic_names(client, alice, collection_id) == ["Cells", "Evolution", "Genetics"]


def test_rename_validation(client, alice):
    collection_id, _, _ = two_documents(client, alice)
    cells = topic_ids(client, alice, collection_id)["Cells"]

    unusable = client.patch(f"{TOPICS}/{cells}", json={"name": "!!!"}, headers=alice)
    assert unusable.status_code == 422
    assert unusable.json()["error"]["code"] == "invalid_topic_name"

    for payload in ({}, {"name": ""}, {"name": "x" * 201}, {"name": "ok", "owner_id": "x"}):
        assert client.patch(f"{TOPICS}/{cells}", json=payload, headers=alice).status_code == 422


# ---- Merge ----


def test_merge_moves_sections_and_stays_merged(client, alice):
    collection_id, first, _ = two_documents(client, alice)
    ids = topic_ids(client, alice, collection_id)

    response = client.post(
        f"{TOPICS}/{ids['Genetics']}/merge", json={"target_id": ids["Cells"]}, headers=alice
    )

    assert response.status_code == 200
    body = response.json()
    assert (
        body["name"], 
        body["document_count"], 
        body["section_count"], 
        body["is_user_edited"]) == (
        "Cells",
        2,
        3,
        True,
    )
    assert client.get(f"{TOPICS}/{ids['Genetics']}", headers=alice).status_code == 404
    assert topic_names(client, alice, collection_id) == ["Cells", "Evolution"]

    refreshed = client.post(
        f"{COLLECTIONS}/{collection_id}/topics/refresh", 
        headers=alice).json()
    assert (refreshed["created"], refreshed["removed"]) == (0, 0)
    assert client.post(f"{DOCUMENTS}/{first}/reprocess", headers=alice).status_code == 202
    assert topic_names(client, alice, collection_id) == ["Cells", "Evolution"]


def test_invalid_merges(client, alice):
    collection_id, _, _ = two_documents(client, alice)
    ids = topic_ids(client, alice, collection_id)

    same = client.post(
        f"{TOPICS}/{ids['Cells']}/merge", 
        json={"target_id": ids["Cells"]}, 
        headers=alice
    )
    assert same.status_code == 400
    assert same.json()["error"]["code"] == "invalid_merge"

    other_collection = make_collection(client, alice, "Chemistry")
    upload_pdf(client, alice, other_collection, cells_genetics(), "c.pdf")
    other_cells = topic_ids(client, alice, other_collection)["Cells"]
    across = client.post(
        f"{TOPICS}/{ids['Cells']}/merge", json={"target_id": other_cells}, headers=alice
    )
    assert across.status_code == 400

    unknown = client.post(
        f"{TOPICS}/{ids['Cells']}/merge", json={"target_id": str(uuid.uuid4())}, headers=alice
    )
    assert unknown.status_code == 404
    assert client.post(f"{TOPICS}/{ids['Cells']}/merge", json={}, headers=alice).status_code == 422


# ---- Isolation and input checks ----


def test_other_users_cannot_touch_a_users_topics(client, alice, bob):
    collection_id, first, _ = two_documents(client, alice)
    ids = topic_ids(client, alice, collection_id)
    bobs_collection = make_collection(client, bob)
    bobs_topic = upload_pdf(client, bob, bobs_collection, cells_genetics(), "b.pdf")
    assert status_of(client, bob, bobs_topic)["status"] == "ready"
    bobs_cells = topic_ids(client, bob, bobs_collection)["Cells"]

    probes = [
        client.get(f"{COLLECTIONS}/{collection_id}/topics", headers=bob),
        client.post(f"{COLLECTIONS}/{collection_id}/topics/refresh", headers=bob),
        client.get(f"{TOPICS}/{ids['Cells']}", headers=bob),
        client.get(f"{TOPICS}/{ids['Cells']}/sources", headers=bob),
        client.patch(f"{TOPICS}/{ids['Cells']}", json={"name": "Hijacked"}, headers=bob),
        client.post(f"{TOPICS}/{ids['Cells']}/merge", json={"target_id": bobs_cells}, headers=bob),
        client.post(f"{TOPICS}/{bobs_cells}/merge", json={"target_id": ids["Cells"]}, headers=bob),
        client.get(f"{DOCUMENTS}/{first}/topics", headers=bob),
    ]
    assert [response.status_code for response in probes] == [404] * len(probes)
    assert topic_names(client, alice, collection_id) == ["Cells", "Evolution", "Genetics"]


def test_topics_require_authentication_and_valid_ids(client, alice):
    collection_id, _, _ = two_documents(client, alice)
    assert client.get(f"{COLLECTIONS}/{collection_id}/topics").status_code == 401
    assert client.get(f"{TOPICS}/{uuid.uuid4()}", headers=alice).status_code == 404
    assert client.get(f"{TOPICS}/not-a-uuid", headers=alice).status_code == 422