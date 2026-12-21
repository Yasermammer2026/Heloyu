"""Every table that points at a person is listed for export and deletion, so none is forgotten (DATA-03)."""

from sqlalchemy import Table

import heloyu.models  # noqa: F401  (registers every model)
from heloyu.infrastructure.db import Base
from heloyu.modules.privacy.inventory import ABOUT_THEM, OWNED


def user_columns() -> set[tuple[str, str]]:
    found = set()
    for table in Base.metadata.tables.values():
        for column in table.columns:
            if any(fk.column.table.name == "users" for fk in column.foreign_keys):
                found.add((table.name, column.name))
    return found


def test_every_reference_to_a_person_is_in_the_inventory() -> None:
    listed = {(entry.table.name, entry.owner) for entry in (*OWNED, *ABOUT_THEM)}
    assert user_columns() == listed


def test_excluded_columns_exist_and_secrets_never_leave() -> None:
    for entry in (*OWNED, *ABOUT_THEM):
        table: Table = entry.table
        assert entry.exclude <= set(table.columns.keys()), entry
    exported = {entry.table.name: entry for entry in OWNED if entry.export}
    assert "email_hash" in exported["university_memberships"].exclude
    assert "storage_key" in exported["media_objects"].exclude
    assert "data_exports" not in exported


def test_safety_records_are_kept_pseudonymised_and_personal_data_is_deleted() -> None:
    kept = {(entry.table.name, entry.owner) for entry in (*OWNED, *ABOUT_THEM) if entry.on_delete == "keep"}
    assert kept == {
        ("reports", "reporter_id"),
        ("reports", "subject_id"),
        ("moderation_cases", "subject_id"),
        ("account_restrictions", "user_id"),
        ("account_deletions", "user_id"),
    }
