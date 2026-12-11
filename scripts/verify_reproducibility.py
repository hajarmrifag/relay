"""Rebuild Phase 01 outputs and compare exact local hashes; exclude run timings."""

import hashlib
import json
import subprocess
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    files = sorted(
        [
            p
            for p in Path("reports").iterdir()
            if p.suffix in [".csv", ".json"] and p.name != "reproducibility.json"
        ]
        + list(Path("figures").glob("*.png"))
        + list(Path("figures").glob("*.svg"))
        + [Path("DATA_DICTIONARY.md"), Path("docs/DATA_AUDIT.md")]
    )
    before = {str(p): digest(p) for p in files}
    subprocess.run(["make", "reproduce"], check=True)
    after = {str(p): digest(p) for p in files}
    changed = [p for p in before if before[p] != after[p]]
    Path("reports/reproducibility.json").write_text(
        json.dumps(
            {
                "method": "Re-run make reproduce against unchanged locked inputs and compare SHA-256 of all measured CSV/JSON reports, PNG/SVG figures and generated audit/dictionary",
                "excluded": "JUnit, test console timing, GitHub status snapshot, source refresh metadata and this verification result",
                "artifacts_checked": len(files),
                "different_artifacts": changed,
                "sha256": after,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"REPRODUCIBILITY: {len(files)} artifacts checked; {len(changed)} different")
    if changed:
        raise SystemExit(1)
