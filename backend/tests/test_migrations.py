from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

MIGRATION = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "0004_enable_rls.py"


def _load_migration():
    spec = importlib.util.spec_from_file_location("migration_0004_enable_rls", MIGRATION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Inspector:
    def get_table_names(self) -> list[str]:
        return ["alembic_version", "users", 'weird"name']


def test_rls_migration_enables_postgres_tables(monkeypatch) -> None:
    migration = _load_migration()
    executed: list[str] = []
    migration.op = SimpleNamespace(
        get_bind=lambda: SimpleNamespace(dialect=SimpleNamespace(name="postgresql")),
        execute=executed.append,
    )
    monkeypatch.setattr(migration.sa, "inspect", lambda _bind: _Inspector())

    migration.upgrade()
    assert executed == [
        'ALTER TABLE "users" ENABLE ROW LEVEL SECURITY',
        'ALTER TABLE "weird""name" ENABLE ROW LEVEL SECURITY',
    ]

    executed.clear()
    migration.downgrade()
    assert executed == [
        'ALTER TABLE "users" DISABLE ROW LEVEL SECURITY',
        'ALTER TABLE "weird""name" DISABLE ROW LEVEL SECURITY',
    ]


def test_rls_migration_is_noop_on_sqlite(monkeypatch) -> None:
    migration = _load_migration()
    executed: list[str] = []
    migration.op = SimpleNamespace(
        get_bind=lambda: SimpleNamespace(dialect=SimpleNamespace(name="sqlite")),
        execute=executed.append,
    )

    migration.upgrade()
    migration.downgrade()
    assert executed == []
