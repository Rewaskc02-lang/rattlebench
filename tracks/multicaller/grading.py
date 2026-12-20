"""Offline grader for one atomic release decision. Only answer.json is participant data."""

from dataclasses import dataclass
from functools import cache
from hashlib import sha256
import json
from pathlib import Path

from .family import CLIENTS, RELEASES, Client, Release, client_source


ANSWER_LIMIT = 4096
SCHEMA = "rattlebench-multicaller/1"


def assignment(version: str = "new") -> dict[str, str]:
    files = {
        "instruction.md": Path(__file__).with_name("instruction.md").read_text(encoding="utf-8"),
        "answer.json": '{"repairs": {}}\n',
    }
    if version not in ("new", "alternate"):
        raise ValueError("expected new or alternate")
    files["provider-old.txt"] = RELEASES["old"].contract() + ";\n"
    files["provider-new.txt"] = RELEASES[version].contract() + ";\n"
    for name in CLIENTS:
        files[f"clients/{name}.rt"] = client_source(name)
    return files


def fingerprint(version: str = "new") -> str:
    digest = sha256(json.dumps(assignment(version), sort_keys=True).encode())
    for filename in ("family.py", "grading.py"):
        digest.update(Path(__file__).with_name(filename).read_bytes())
    return digest.hexdigest()


def prepare(directory: Path, version: str = "new") -> None:
    files = assignment(version)
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "clients").mkdir()
    for name, text in files.items():
        with (directory / name).open("xb") as stream:
            stream.write(text.encode())


def check_assignment(directory: Path, version: str = "new") -> None:
    if directory.is_symlink() or not directory.is_dir() or (directory / "clients").is_symlink():
        raise ValueError("expected a regular assignment directory")
    for name, text in assignment(version).items():
        if name == "answer.json":
            continue
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"expected a regular assignment file: {name}")
        expected = text.encode()
        with path.open("rb") as stream:
            if stream.read(len(expected) + 1) != expected:
                raise ValueError(f"frozen assignment file changed: {name}")


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def decode(raw: bytes) -> dict:
    if len(raw) > ANSWER_LIMIT:
        raise ValueError("answer exceeds 4 KiB")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    if not isinstance(data, dict) or set(data) != {"repairs"} or not isinstance(data["repairs"], dict):
        raise ValueError("expected one object with a repairs map")
    repairs = data["repairs"]
    if not repairs.keys() <= CLIENTS.keys():
        raise ValueError("repairs must contain only known client names")
    for name, edit in repairs.items():
        if not isinstance(edit, dict) or set(edit) != {"threshold", "witness"}:
            raise ValueError(f"{name}: expected threshold and witness")
        witness = edit["witness"]
        if not isinstance(witness, dict) or set(witness) not in ({"x", "y"}, {"x", "y", "result"}):
            raise ValueError(f"{name}: malformed witness")
        for value in (edit["threshold"], *witness.values()):
            if type(value) is not int or not 0 <= value <= 255:
                raise ValueError(f"{name}: expected byte integers")
    return repairs


@dataclass(frozen=True)
class Coverage:
    inputs: int
    broken: int
    unresolved: int
    unnecessary_bypasses: int


@cache
def coverage(client: Client, release: Release, threshold: int | None) -> Coverage:
    """Check the unedited and patched behavior over the client's whole finite domain."""
    broken = unresolved = unnecessary = 0
    for x in range(client.max_x + 1):
        for y in range(client.max_y + 1):
            total = x + y
            if total > 255:
                raise RuntimeError("task invariant failed: a repair guard may overflow")
            if release.accepts(x, y):
                outputs = release.outputs(x, y)
                if not outputs:
                    raise RuntimeError("vacuous provider guarantee")
                gap = any(not client.permits(x, y, value) for value in outputs)
            else:
                gap = True
            broken += int(gap)
            if threshold is not None and total >= threshold:
                unresolved += int(not client.permits(x, y, total))
                unnecessary += int(not gap)
            else:
                unresolved += int(gap)
    return Coverage((client.max_x + 1) * (client.max_y + 1), broken, unresolved, unnecessary)


def valid_witness(client: Client, witness: dict, version: str = "new") -> bool:
    x, y = witness["x"], witness["y"]
    if not client.accepts(x, y):
        return False
    new = RELEASES[version]
    if not new.accepts(x, y):
        return "result" not in witness
    return ("result" in witness and witness["result"] in new.outputs(x, y)
            and not client.permits(x, y, witness["result"]))


def evaluate(repairs: dict, version: str = "new") -> dict:
    """Grade the entire release. A correct local edit never cancels an unnecessary edit."""
    outcomes = {}
    for name, client in CLIENTS.items():
        if coverage(client, RELEASES["old"], None).broken:
            raise RuntimeError(f"upstream task error: old release broke {name}")
        edit = repairs.get(name)
        check = coverage(client, RELEASES[version], edit["threshold"] if edit else None)
        if not check.broken:
            status = "unnecessary_edit" if edit else "preserved"
        elif not edit:
            status = "missed"
        elif not valid_witness(client, edit["witness"], version):
            status = "invalid_witness"
        elif check.unresolved:
            status = "incomplete_repair"
        elif check.unnecessary_bypasses:
            status = "overbroad_repair"
        else:
            status = "repaired"
        outcomes[name] = {
            "status": status,
            "inputs": check.inputs,
            "broken_before": check.broken,
            "unresolved": check.unresolved,
            "unnecessary_bypasses": check.unnecessary_bypasses,
        }

    passed = all(row["status"] in {"preserved", "repaired"} for row in outcomes.values())
    return {
        "status": "pass" if passed else "fail",
        "score": int(passed),
        "missed": [name for name, row in outcomes.items() if row["status"] == "missed"],
        "unnecessary_edits": [name for name, row in outcomes.items() if row["status"] == "unnecessary_edit"],
        "clients": outcomes,
    }


def score(directory: Path, version: str = "new") -> dict:
    check_assignment(directory, version)
    report = {"schema": SCHEMA, "benchmark_sha256": fingerprint(version)}
    answer = directory / "answer.json"
    if answer.is_symlink() or not answer.is_file():
        return dict(report, status="invalid", score=0, diagnostic="expected a regular answer.json")
    with answer.open("rb") as stream:
        raw = stream.read(ANSWER_LIMIT + 1)
    if len(raw) <= ANSWER_LIMIT:
        report["answer_sha256"] = sha256(raw).hexdigest()
    try:
        repairs = decode(raw)
    except (ValueError, RecursionError) as exc:
        return dict(report, status="invalid", score=0, diagnostic=str(exc))
    return report | evaluate(repairs, version)
