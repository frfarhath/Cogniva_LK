# backend/tests/test_collections.py
"""Collection endpoints, including ownership isolation."""

import uuid

import pytest

BASE = "/api/v1/collections"


def create(client, headers, name="Biology", **extra):
    return client.post(BASE, json={"name": name, **extra}, headers=headers)


def test_collections_require_authentication(client):
    assert client.get(BASE).status_code == 401
    assert client.post(BASE, json={"name": "x"}).status_code == 401


def test_create_then_get_roundtrip(client, alice):
    response = create(client, alice, "  Biology  ", description="Cells and genetics")
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Biology"  # whitespace trimmed
    assert body["description"] == "Cells and genetics"
    assert body["document_count"] == 0

    fetched = client.get(f"{BASE}/{body['id']}", headers=alice)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == body["id"]


def test_duplicate_name_is_a_conflict(client, alice):
    assert create(client, alice).status_code == 201
    response = create(client, alice)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "collection_name_taken"


def test_same_name_is_allowed_for_different_users(client, alice, bob):
    assert create(client, alice).status_code == 201
    assert create(client, bob).status_code == 201


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": ""},
        {"name": "   "},
        {"name": "x" * 201},
        {"name": None},
        {"name": "ok", "owner_id": str(uuid.uuid4())},
        {"name": "ok", "description": "d" * 2001},
    ],
)
def test_invalid_create_payloads_are_rejected(client, alice, payload):
    assert client.post(BASE, json=payload, headers=alice).status_code == 422


def test_list_is_paginated_and_scoped_to_the_owner(client, alice, bob):
    for index in range(5):
        create(client, alice, f"course {index}")
    create(client, bob, "bobs secret course")

    first = client.get(BASE, params={"limit": 2, "offset": 0}, headers=alice).json()
    assert first["total"] == 5
    assert first["limit"] == 2
    assert len(first["items"]) == 2

    names = set()
    for offset in (0, 2, 4):
        page = client.get(BASE, params={"limit": 2, "offset": offset}, headers=alice).json()
        names |= {item["name"] for item in page["items"]}
    assert names == {f"course {i}" for i in range(5)}

    assert client.get(BASE, headers=bob).json()["total"] == 1


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_pagination_bounds_are_validated(client, alice, params):
    assert client.get(BASE, params=params, headers=alice).status_code == 422


def test_patch_changes_only_the_fields_sent(client, alice):
    collection = create(client, alice, "Chemistry", description="Atoms").json()
    url = f"{BASE}/{collection['id']}"

    renamed = client.patch(url, json={"name": "Organic Chemistry"}, headers=alice).json()
    assert renamed["name"] == "Organic Chemistry"
    assert renamed["description"] == "Atoms"

    cleared = client.patch(url, json={"description": None}, headers=alice).json()
    assert cleared["description"] is None
    assert cleared["name"] == "Organic Chemistry"

    unchanged = client.patch(url, json={}, headers=alice)
    assert unchanged.status_code == 200
    assert unchanged.json()["name"] == "Organic Chemistry"


def test_patch_rejects_null_name_and_conflicting_name(client, alice):
    first = create(client, alice, "First").json()
    create(client, alice, "Second")
    url = f"{BASE}/{first['id']}"

    assert client.patch(url, json={"name": None}, headers=alice).status_code == 422
    conflict = client.patch(url, json={"name": "Second"}, headers=alice)
    assert conflict.status_code == 409
    assert client.get(url, headers=alice).json()["name"] == "First"


def test_delete_removes_the_collection(client, alice):
    collection = create(client, alice).json()
    url = f"{BASE}/{collection['id']}"
    assert client.delete(url, headers=alice).status_code == 204
    assert client.get(url, headers=alice).status_code == 404
    assert client.delete(url, headers=alice).status_code == 404


def test_other_users_cannot_read_modify_or_delete_a_collection(client, alice, bob):
    collection = create(client, alice, "Private").json()
    url = f"{BASE}/{collection['id']}"

    assert client.get(url, headers=bob).status_code == 404
    assert client.patch(url, json={"name": "Hijacked"}, headers=bob).status_code == 404
    assert client.delete(url, headers=bob).status_code == 404

    still_there = client.get(url, headers=alice)
    assert still_there.status_code == 200
    assert still_there.json()["name"] == "Private"


def test_unknown_and_malformed_ids(client, alice):
    assert client.get(f"{BASE}/{uuid.uuid4()}", headers=alice).status_code == 404
    assert client.get(f"{BASE}/not-a-uuid", headers=alice).status_code == 422