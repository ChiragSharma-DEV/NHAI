from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from app.schemas import Rule


def _iter_rule_dicts(raw: Any, source_path: Path) -> list[dict[str, Any]]:
    if raw is None:
        return []
    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, dict):
        if "rules" in raw and isinstance(raw["rules"], list):
            items = raw["rules"]
        else:
            items = [raw]
    else:
        raise ValueError(f"Unsupported YAML root type in {source_path}: {type(raw).__name__}")

    result: list[dict[str, Any]] = []
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"Rule entry #{idx} in {source_path} must be a mapping")
        result.append(item)
    return result


def load_rules(rules_dir: Path) -> list[Rule]:
    """Load and validate all YAML rule definitions in ``rules_dir``."""
    rules_dir = Path(rules_dir)
    if not rules_dir.exists():
        raise FileNotFoundError(f"Rules directory does not exist: {rules_dir}")
    if not rules_dir.is_dir():
        raise NotADirectoryError(f"Rules path is not a directory: {rules_dir}")

    yaml_files = sorted(
        [p for p in rules_dir.iterdir() if p.is_file() and p.suffix.lower() in {".yaml", ".yml"}],
        key=lambda p: p.name,
    )

    rules: list[Rule] = []
    seen_ids: set[str] = set()
    for path in yaml_files:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        for entry in _iter_rule_dicts(raw, path):
            rule = Rule.model_validate(entry)
            if rule.id in seen_ids:
                raise ValueError(f"Duplicate rule id '{rule.id}' found in {path}")
            seen_ids.add(rule.id)
            rules.append(rule)

    return rules
