from uuid import uuid4

from fastapi.testclient import TestClient


def create_user(client: TestClient, name: str = "Test User"):
    email = f"{uuid4().hex}@example.com"
    password = "testpassword123"

    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "name": name,
            "password": password,
        },
    )
    assert response.status_code == 201

    login_response = client.post(
        "/auth/login",
        data={
            "username": email,
            "password": password,
        },
    )
    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}


def create_note(client: TestClient, headers: dict):
    response = client.post(
        "/notes",
        headers=headers,
        json={
            "title": "Test Note",
            "content": "Testing soft delete",
            "is_pinned": False,
        },
    )
    assert response.status_code == 201
    return response.json()


def test_soft_delete_and_trash(client: TestClient):
    headers = create_user(client)
    note = create_note(client, headers)
    note_id = note["id"]

    delete_response = client.delete(
        f"/notes/{note_id}", headers=headers
    )
    assert delete_response.status_code == 204

    # Deleted notes should not appear in active notes.
    active_response = client.get("/notes", headers=headers)
    assert all(n["id"] != note_id for n in active_response.json())

    # Deleted notes should not be accessible normally.
    get_response = client.get(
        f"/notes/{note_id}", headers=headers
    )
    assert get_response.status_code == 404

    # Deleted notes should appear in trash.
    trash_response = client.get("/notes/trash", headers=headers)
    assert trash_response.status_code == 200

    trashed_note = next(
        n for n in trash_response.json() if n["id"] == note_id
    )
    assert trashed_note["deleted_at"] is not None


def test_restore_note(client: TestClient):
    headers = create_user(client)
    note = create_note(client, headers)
    note_id = note["id"]

    client.delete(f"/notes/{note_id}", headers=headers)

    response = client.post(
        f"/notes/{note_id}/restore", headers=headers
    )

    assert response.status_code == 200
    assert response.json()["id"] == note_id

    # Restored note should appear in active notes again.
    active_response = client.get("/notes", headers=headers)
    assert any(n["id"] == note_id for n in active_response.json())


def test_delete_conflicts(client: TestClient):
    headers = create_user(client)
    note = create_note(client, headers)
    note_id = note["id"]

    # Cannot permanently delete an active note.
    response = client.delete(
        f"/notes/{note_id}/permanent", headers=headers
    )
    assert response.status_code == 409

    # Move it to trash.
    client.delete(f"/notes/{note_id}", headers=headers)

    # Deleting it again should return 404.
    response = client.delete(
        f"/notes/{note_id}", headers=headers
    )
    assert response.status_code == 404

    # Restoring an active note should return 409.
    client.post(f"/notes/{note_id}/restore", headers=headers)

    response = client.post(
        f"/notes/{note_id}/restore", headers=headers
    )
    assert response.status_code == 409


def test_permanent_delete(client: TestClient):
    headers = create_user(client)
    note = create_note(client, headers)
    note_id = note["id"]

    client.delete(f"/notes/{note_id}", headers=headers)

    response = client.delete(
        f"/notes/{note_id}/permanent", headers=headers
    )
    assert response.status_code == 204

    # Permanently deleted note should not exist.
    response = client.get(
        f"/notes/{note_id}", headers=headers
    )
    assert response.status_code == 404


def test_user_cannot_access_another_users_note(client: TestClient):
    user_a = create_user(client, "User A")
    user_b = create_user(client, "User B")

    note = create_note(client, user_a)
    note_id = note["id"]

    response = client.get(
        f"/notes/{note_id}", headers=user_b
    )
    assert response.status_code == 404

    response = client.delete(
        f"/notes/{note_id}", headers=user_b
    )
    assert response.status_code == 404

    response = client.patch(
        f"/notes/{note_id}",
        headers=user_b,
        json={"title": "Unauthorized update"},
    )
    assert response.status_code == 404


def test_empty_trash_only_deletes_own_trashed_notes(
    client: TestClient,
):
    user_a = create_user(client, "User A")
    user_b = create_user(client, "User B")

    # User A creates one active and one trashed note.
    active_note = create_note(client, user_a)
    trashed_note = create_note(client, user_a)

    client.delete(
        f"/notes/{trashed_note['id']}", headers=user_a
    )

    # User B creates a trashed note.
    other_note = create_note(client, user_b)
    client.delete(
        f"/notes/{other_note['id']}", headers=user_b
    )

    response = client.delete("/notes/trash", headers=user_a)
    assert response.status_code == 204

    # User A's active note should still exist.
    response = client.get(
        f"/notes/{active_note['id']}", headers=user_a
    )
    assert response.status_code == 200

    # User A's trash should be empty.
    response = client.get("/notes/trash", headers=user_a)
    assert response.json() == []

    # User B's trashed note should remain untouched.
    response = client.get("/notes/trash", headers=user_b)
    assert any(n["id"] == other_note["id"] for n in response.json())