"""Capture current upstream metadata. Network access required; never invent a release."""

import datetime
import hashlib
import json
import time
import urllib.request
from pathlib import Path

OUT = Path("provenance")
OUT.mkdir(exist_ok=True)


def fetch(url, destination):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, headers={"User-Agent": "RELAY-Phase01-audit"}),
                timeout=60,
            ) as response:
                data = response.read()
            Path(destination).parent.mkdir(parents=True, exist_ok=True)
            Path(destination).write_bytes(data)
            return data
        except Exception:
            if attempt == 2:
                raise
            time.sleep(1 + attempt)


if __name__ == "__main__":
    urls = {
        "hf_dataset.json": "https://huggingface.co/api/datasets/Self-Organizing-Production-Logistics/MoRoOp",
        "hf_refs.json": "https://huggingface.co/api/datasets/Self-Organizing-Production-Logistics/MoRoOp/refs",
        "kth_record.json": "https://datarepository.kth.se/api/records/sng0b-6s915",
        "kth_latest.json": "https://datarepository.kth.se/api/records/sng0b-6s915/versions/latest",
        "toolkit_repository.json": "https://api.github.com/repos/JaFeKl/moroop-dataset-toolkit",
        "toolkit_tags.json": "https://api.github.com/repos/JaFeKl/moroop-dataset-toolkit/tags",
        "toolkit_releases.json": "https://api.github.com/repos/JaFeKl/moroop-dataset-toolkit/releases",
    }
    evidence = []
    for name, url in urls.items():
        try:
            b = fetch(url, OUT / name)
            evidence.append(
                dict(
                    path=name,
                    url=url,
                    sha256=hashlib.sha256(b).hexdigest(),
                    retrieved_at=datetime.datetime.now(datetime.UTC).isoformat(),
                )
            )
            print(name, len(b), flush=True)
        except Exception as exc:
            evidence.append(dict(path=name, url=url, error=str(exc)))
            print(name, str(exc), flush=True)
    (OUT / "source_capture.json").write_text(json.dumps(evidence, indent=2) + "\n")
