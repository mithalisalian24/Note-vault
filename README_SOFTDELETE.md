# Soft Delete for Notes

## Overview

This feature implements soft deletion for notes.

Instead of permanently deleting a note immediately, the application stores the deletion date and time in the `deleted_at` column.

- Active notes have `deleted_at = NULL`.
- Deleted notes have a timestamp in `deleted_at`.
- Deleted notes are hidden from the normal notes list.
- Users can view deleted notes in the trash.
- Users can restore notes or permanently delete them.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| DELETE | `/notes/{id}` | Move a note to trash |
| GET | `/notes` | List active notes |
| GET | `/notes/{id}` | Get an active note |
| PATCH | `/notes/{id}` | Update an active note |
| GET | `/notes/trash` | List deleted notes |
| DELETE | `/notes/trash` | Permanently delete all notes in the user's trash |
| POST | `/notes/{id}/restore` | Restore a deleted note |
| DELETE | `/notes/{id}/permanent` | Permanently delete a trashed note |

## Running Tests

Run the automated tests using:

```bash
uv run pytest -v

## Relationship Handling

Soft-deleted notes still exist in the database, so they may still appear in ORM relationships such as:

- `User.notes`
- `Tag.notes`

SQLAlchemy relationships do not automatically exclude soft-deleted notes.

To avoid exposing deleted notes:
- Use queries that filter with `Note.deleted_at.is_(None)` when fetching active notes.
- Do not expose relationship collections directly without filtering.
- Use the trash query to retrieve deleted notes intentionally.