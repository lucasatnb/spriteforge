from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator


def test_example_matches_schema() -> None:
    root = Path(__file__).resolve().parents[1]
    schema = json.loads((root / "schema" / "sforge.schema.json").read_text(encoding="utf-8"))
    project = json.loads((root / "examples" / "hero.sforge").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    errors = list(Draft202012Validator(schema).iter_errors(project))
    assert not errors, "\n".join(error.message for error in errors)
