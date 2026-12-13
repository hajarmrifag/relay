"""Offline install into an isolated temporary target and exercise packaged replay against real data."""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from relay import __version__

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--store", type=Path, default=Path(".local/engine"))
    p.add_argument("--output", type=Path, default=Path(".local/wheel-smoke.json"))
    args = p.parse_args()
    wheel = Path(f"dist/relay_robotics-{__version__}-py3-none-any.whl").resolve()
    with zipfile.ZipFile(wheel) as z:
        members = z.namelist()
        assert sum(name.endswith(".sql") for name in members) == 6
        assert not any(name.endswith((".parquet", ".duckdb", ".zip")) for name in members)
    with tempfile.TemporaryDirectory(prefix="relay-wheel-") as target:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-index",
                "--no-deps",
                "--target",
                target,
                str(wheel),
            ],
            check=True,
            capture_output=True,
        )
        code = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import relay
assert Path(relay.__file__).is_relative_to(Path(sys.argv[1]))
from relay.cli import main
raise SystemExit(main(['replay', '--store', sys.argv[2], '--shift', '2026_07_27_evening',
    '--variant', 'raw', '--operation', '26515ac5-cdb6-4001-aca2-5ecc89466bdf',
    '--seek', '2026-07-27T19:08:26.300000Z']))
"""
        worker = subprocess.run(
            [sys.executable, "-c", code, target, str(args.store.resolve())],
            check=True,
            text=True,
            capture_output=True,
        )
        trace = json.loads(worker.stdout)
        operation = trace["trace"][0]["frame"]["operations"][0]
        assert operation["outcome"]["value"] == "FAILURE"
    result = {
        "wheel": wheel.name,
        "sha256": hashlib.sha256(wheel.read_bytes()).hexdigest(),
        "version": __version__,
        "sql_resources": 6,
        "dataset_files_in_wheel": 0,
        "isolated_target_import_verified": True,
        "actual_replay_outcome": "FAILURE",
        "evidence": operation["outcome"]["evidence"],
        "method": "Offline --no-deps temporary target; existing locked runtime dependencies; actual source-backed inclusive terminal boundary.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
