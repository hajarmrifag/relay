"""Idempotently create the authorized RELAY milestones and issue backlog via gh."""

import json
import subprocess
from pathlib import Path

REPO = "hajarmrifag/relay"


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True).strip()


def api(path, method=None, **fields):
    args = ["api", path]
    if method:
        args += ["--method", method]
    for k, v in fields.items():
        args += ["-f", f"{k}={v}"]
    return json.loads(gh(*args))


if __name__ == "__main__":
    definitions = json.loads(Path("docs/backlog.json").read_text())
    milestones = api(f"repos/{REPO}/milestones?state=all&per_page=100")
    ms = {m["title"]: m for m in milestones}
    for title, description in definitions["milestones"].items():
        if title not in ms:
            ms[title] = api(
                f"repos/{REPO}/milestones", "POST", title=title, description=description
            )
    existing = json.loads(
        gh(
            "issue",
            "list",
            "--repo",
            REPO,
            "--state",
            "all",
            "--limit",
            "100",
            "--json",
            "number,title,url,state",
        )
    )
    by_title = {i["title"]: i for i in existing}
    records = []
    for item in definitions["issues"]:
        if item["title"] not in by_title:
            # Pass body directly as one subprocess argument; no shell interpolation.
            url = gh(
                "issue",
                "create",
                "--repo",
                REPO,
                "--title",
                item["title"],
                "--body",
                item["body"],
                "--milestone",
                item["milestone"],
            )
            by_title[item["title"]] = {
                "title": item["title"],
                "url": url,
                "number": int(url.rsplit("/", 1)[1]),
                "state": "OPEN",
            }
        records.append({**by_title[item["title"]], "milestone": item["milestone"]})
    Path("provenance/github_backlog.json").write_text(
        json.dumps(
            {
                "repository": REPO,
                "milestones": [
                    {k: m[k] for k in ["number", "title", "html_url", "state"]} for m in ms.values()
                ],
                "issues": records,
            },
            indent=2,
        )
        + "\n"
    )
    print(
        json.dumps(
            {"repository": REPO, "milestones": len(ms), "issues": len(records)},
            indent=2,
        )
    )
