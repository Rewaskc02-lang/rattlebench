"""Export four public upgrade tasks for Harbor or score one round of answers."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import shlex
import shutil
from types import ModuleType

from integrations.harbor.__main__ import write
from integrations.harbor.contracts import IMAGE
from integrations.harbor.upgrade_grade import grade
from tracks.multicaller import family as frame_model, grading as frames, pair
from tracks.upgrade_windows import assignment as windows, family as window_model
from tracks.upgrade_windows import grading as window_grading


@dataclass(frozen=True)
class Track:
    source: ModuleType
    model: ModuleType
    grading: ModuleType
    versions: tuple[str, ...]

    def releases(self) -> dict[str, str]:
        # Opaque, repeatable names also prevent silently rescoring a stale export.
        return {f"upgrade-{self.source.fingerprint(v)[:16]}": v for v in self.versions}


TRACKS = {
    "frames": Track(frames, frame_model, frames, pair.VERSIONS),
    "windows": Track(windows, window_model, window_grading, window_model.VERSIONS),
}


def export_task(folder: Path, track: Track, version: str) -> None:
    folder.mkdir()
    for file in ("LICENSE", "NOTICE"):
        shutil.copyfile(Path(__file__).resolve().parents[2] / file, folder / file)
    write(folder / "task.toml", f'''schema_version = "1.4"
artifacts = ["/app/answer.json"]

[task]
name = "rattle-stack/{folder.name}"

[metadata]
category = "programming"

[agent]
timeout_sec = 600.0

[environment]
workdir = "/app"
cpus = 1
memory_mb = 2048
storage_mb = 4096

[verifier]
environment_mode = "separate"
timeout_sec = 60.0

[verifier.environment]
network_mode = "no-network"
cpus = 1
memory_mb = 512
storage_mb = 2048
workdir = "/app"
''')
    for file, text in track.source.assignment(version).items():
        output = folder if file == "instruction.md" else folder / "environment"
        write(output / file, text)
    write(folder / "environment/Dockerfile", f"""FROM {IMAGE}
WORKDIR /app
COPY answer.json provider-old.txt provider-new.txt /app/
COPY clients/ /app/clients/
""")

    answer = json.dumps(track.model.reference_answer(version), sort_keys=True)
    write(folder / "solution/solve.sh",
          f"#!/bin/sh\nset -eu\nprintf '%s\\n' {shlex.quote(answer)} > /app/answer.json\n")

    tests = folder / "tests"
    write(tests / "Dockerfile", f"FROM {IMAGE}\nWORKDIR /app\nCOPY . /tests/\n")
    write(tests / "test.sh", "#!/bin/sh\nset -eu\nexec python3 -I -B /tests/grade.py\n")
    write(tests / "release", version + "\n")
    package = tests / "upgrade_model"
    write(package / "__init__.py", "")
    for module in (track.model, track.grading):
        source = Path(module.__file__)
        shutil.copyfile(source, package / source.name)
    shutil.copyfile(Path(__file__).with_name("upgrade_grade.py"), tests / "grade.py")


def export_upgrades(destination: Path) -> int:
    destination.mkdir(parents=True, exist_ok=False)
    count = 0
    for track in TRACKS.values():
        for name, version in track.releases().items():
            export_task(destination / name, track, version)
            count += 1
    return count


def score_round(directory: Path) -> dict:
    """Regrade a single static round, keeping the two family scores separate."""
    expected = {name for track in TRACKS.values() for name in track.releases()}
    if (directory.is_symlink() or not directory.is_dir()
            or {p.name for p in directory.iterdir()} != expected):
        raise ValueError("expected one folder per upgrade from this benchmark revision")
    families = {}
    for family, track in TRACKS.items():
        results = {}
        for name, version in track.releases().items():
            folder = directory / name
            if (folder.is_symlink() or not folder.is_dir()
                    or {p.name for p in folder.iterdir()} - {"answer.json"}):
                raise ValueError(f"expected an answer folder containing only answer.json: {name}")
            result = grade(folder / "answer.json", track.grading, version)
            results[name] = {"benchmark_sha256": track.source.fingerprint(version)} | result
        passed = sum(row["score"] for row in results.values())
        families[family] = {
            "pair_score": int(passed == len(track.versions)),
            "releases_passed": passed,
            "releases_total": len(track.versions),
            "results": results,
        }
    return {"schema": "rattlebench-harbor-upgrades/1", "families": families}


def main(argv=None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path, help="new export directory or saved round")
    cli.add_argument("--score", action="store_true", help="score saved answers and print JSON")
    args = cli.parse_args(argv)
    try:
        if args.score:
            report = score_round(args.directory)
            print(json.dumps(report, sort_keys=True))
            return 0 if all(row["pair_score"] for row in report["families"].values()) else 1
        count = export_upgrades(args.directory)
    except (OSError, ValueError, RuntimeError) as exc:
        cli.error(str(exc))
    print(f"Exported {count} independent upgrade tasks to {args.directory}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
