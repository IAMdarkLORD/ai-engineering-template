---
paths:
  - "**/*.py"
  - "**/pyproject.toml"
---
# Python rules

- Python 3.11+; type hints on public functions; Ruff for lint+format; pytest for tests.
- Pydantic (v2) for boundary validation; SQLAlchemy 2.x style or the project's ORM; Alembic migrations.
- No mutable default arguments; no bare `except:`; use `logging`, not `print`, in services.
- Mark slow tests `@pytest.mark.integration`; `scripts/verify.sh fast` excludes them.
