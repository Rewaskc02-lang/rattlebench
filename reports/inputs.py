"""Read local JSON records without copying answer text or diagnostics into reports."""
from hashlib import sha256
import json
from pathlib import Path
import re


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def reject_constant(value):
    raise ValueError("expected standard JSON numbers")


def read(path: Path, schema: str) -> tuple[dict, str]:
    require(not path.is_symlink() and path.is_file(), f"{path.name}: expected a regular JSON file")
    raw = path.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject_constant)
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"{path.name}: invalid JSON ({exc})") from exc
    require(isinstance(data, dict) and data.get("schema") == schema,
            f"{path.name}: expected schema {schema}")
    return data, sha256(raw).hexdigest()


def fields(value, expected, context):
    require(isinstance(value, dict) and value.keys() == set(expected),
            f"{context}: expected fields {', '.join(sorted(expected))}")


def label(value, field):
    require(isinstance(value, str) and value and value == value.strip() and value.isprintable(),
            f"expected a nonempty {field}")
    return value


def names(items, field):
    require(isinstance(items, list) and items, f"expected a nonempty {field} list")
    for name in items:
        label(name, field)
    require(len(items) == len(set(items)), f"duplicate {field}")


def digest(value, field):
    require(isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value),
            f"invalid {field}")
    return value
