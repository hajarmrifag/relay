"""Recompute real replay evidence and compare deterministically across ingestion generations."""

import argparse
import json
from pathlib import Path

from relay.replay.evaluation import evaluate
from relay.replay.examples import examples
from relay.serialization import json_default


def normalized(value, path=()):
    if isinstance(value, dict):
        return {
            key: (
                Path(item).name
                if key in ("trace_path", "observation_path", "figure")
                else normalized(item, path + (key,))
            )
            for key, item in value.items()
            if not (key in ("generation", "fingerprint") and (not path or path[-1] == "context"))
        }
    if isinstance(value, list):
        return [normalized(item, path + (str(index),)) for index, item in enumerate(value)]
    return value


def serialized(value):
    return json.loads(json.dumps(value, default=json_default))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--store", type=Path, default=Path(".local/engine"))
    p.add_argument("--directory", type=Path, default=Path(".local/phase03-verification"))
    args = p.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    actual = serialized(evaluate(args.store))
    expected = json.loads(Path("reports/phase03/evaluation.json").read_text())
    assert normalized(actual) == normalized(expected), "Replay evaluation changed"
    (args.directory / "evaluation.json").write_text(json.dumps(actual, indent=2) + "\n")
    examples(args.store, args.directory / "examples", args.directory / "figures")
    compared = ["evaluation.json"]
    for path in sorted(Path("reports/phase03/examples").glob("*.json")):
        expected = json.loads(path.read_text())
        actual = json.loads((args.directory / "examples" / path.name).read_text())
        assert normalized(actual) == normalized(expected), f"Replay trace changed: {path.name}"
        compared.append(path.name)
    result = {
        "compared": compared,
        "different_artifacts": [],
        "normalization": "Only ingestion generation/fingerprint and demo output-directory paths; all dataset versions, source hashes, identifiers, timestamps, values and reducer versions compared exactly.",
        "figures": "Regenerated from the compared actual observations; raster/font bytes are not portable golden values.",
    }
    (args.directory / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
