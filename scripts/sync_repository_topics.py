#!/usr/bin/env python3
"""Sync required GitHub repository topics from .github/settings.yml."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path


REQUIRED_TOPICS = {"b2-labs", "backblaze-b2", "cloudstorage"}
GITHUB_API = "https://api.github.com"


def load_topics(settings_path: Path) -> list[str]:
    for line in settings_path.read_text().splitlines():
        stripped = line.strip()
        if stripped.startswith("topics:"):
            topics = [topic.strip() for topic in stripped.split(":", 1)[1].split(",")]
            topics = [topic for topic in topics if topic]
            break
    else:
        raise SystemExit(f"No repository.topics entry found in {settings_path}")

    missing = sorted(REQUIRED_TOPICS - set(topics))
    if missing:
        raise SystemExit(f"Missing required topics in {settings_path}: {', '.join(missing)}")

    return topics


def github_api(repo: str, token: str, method: str, payload: dict[str, object] | None = None) -> dict[str, object]:
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()

    request = urllib.request.Request(
        f"{GITHUB_API}/repos/{repo}/topics",
        data=data,
        method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )

    try:
        with urllib.request.urlopen(request) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode()
        raise SystemExit(f"GitHub topics API failed with HTTP {exc.code}: {detail}") from exc


def require_token(env_name: str) -> str:
    token = os.environ.get(env_name)
    if not token:
        raise SystemExit(f"Set {env_name} to a token with repository Administration write access")
    return token


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="GitHub repository in OWNER/REPO form")
    parser.add_argument("--settings", default=".github/settings.yml", type=Path)
    parser.add_argument("--token-env", default="GH_TOKEN", help="Environment variable containing a GitHub token")
    parser.add_argument("--dry-run", action="store_true", help="Print the API payload without writing topics")
    args = parser.parse_args()

    topics = load_topics(args.settings)
    payload = {"names": topics}

    if args.dry_run:
        print(json.dumps({"repo": args.repo, "payload": payload}, indent=2))
        return 0

    token = require_token(args.token_env)
    github_api(args.repo, token, "PUT", payload)
    current_topics = set(github_api(args.repo, token, "GET").get("names", []))
    missing = sorted(set(topics) - current_topics)
    if missing:
        raise SystemExit(f"Required topics were not applied: {', '.join(missing)}")

    print(f"Repository topics synced for {args.repo}: {', '.join(topics)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
