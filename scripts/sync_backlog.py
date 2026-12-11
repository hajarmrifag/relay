"""Refresh GitHub backlog evidence read-only; never recreate renamed issues or milestones."""

import json
import subprocess
from pathlib import Path

REPO = "hajarmrifag/relay"


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True).strip()


if __name__ == "__main__":
    milestones = json.loads(gh("api", f"repos/{REPO}/milestones?state=all&per_page=100"))
    issues = json.loads(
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
            "number,title,url,state,body,milestone",
        )
    )
    if len(issues) >= 100 or len(milestones) >= 100:
        raise SystemExit(
            "Backlog snapshot pagination limit reached; extend pagination before reporting completeness."
        )
    issues.sort(key=lambda item: item["number"])
    records = [
        {k: i[k] for k in ["number", "title", "url", "state"]}
        | {"milestone": i["milestone"]["title"] if i["milestone"] else "Unassigned"}
        for i in issues
    ]
    snapshot = {
        "repository": REPO,
        "milestones": [
            {k: m[k] for k in ["number", "title", "html_url", "state"]} for m in milestones
        ],
        "issues": records,
    }
    Path("provenance/github_backlog.json").write_text(json.dumps(snapshot, indent=2) + "\n")
    definitions = {
        "milestones": {m["title"]: m["description"] for m in milestones},
        "issues": [
            {
                "number": i["number"],
                "title": i["title"],
                "body": i["body"],
                "state": i["state"],
                "milestone": i["milestone"]["title"] if i["milestone"] else None,
            }
            for i in issues
        ],
    }
    Path("docs/backlog.json").write_text(json.dumps(definitions, indent=2) + "\n")
    print(
        json.dumps(
            {
                "repository": REPO,
                "milestones": len(milestones),
                "issues": len(records),
                "mutations": 0,
            }
        )
    )
