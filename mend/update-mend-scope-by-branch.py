#!/usr/bin/env python3
"""
ONLY updates the Mend product-scope string inside each project's inline buildspec.

Does NOT change:
  - privileged mode
  - compute / instance type
  - environment variables
  - VPC, cache, artifacts, secondary sources, webhooks, etc.

Replace:
  BB_aistrike//BB_${SERVICE_NAME}_mend_26_06
with (based on CodeBuild sourceVersion):
  BB_aistrike//BB_${SERVICE_NAME}_main    # sourceVersion == main
  BB_aistrike//BB_${SERVICE_NAME}_master  # sourceVersion == master

Usage (from Development/mend/):
  PYTHONNOUSERSITE=1 python3 update-mend-scope-by-branch.py --dry-run
  PYTHONNOUSERSITE=1 python3 update-mend-scope-by-branch.py
"""

import argparse
import re

import boto3

OLD_SCOPE = "BB_aistrike//BB_${SERVICE_NAME}_mend_26_06"
OLD_SCOPE_RE = re.compile(re.escape(OLD_SCOPE))

PREFIX = "ais-use2-dev"
SKIP_WORD = "common"
DEFAULT_REGION = "us-east-2"

# Fields we intentionally never send to update_project
FORBIDDEN_UPDATE_KEYS = (
    "environment",
    "cache",
    "artifacts",
    "secondarySources",
    "secondarySourceVersions",
    "vpcConfig",
    "logsConfig",
    "fileSystemLocations",
    "timeoutInMinutes",
    "queuedTimeoutInMinutes",
    "encryptionKey",
    "serviceRole",
    "badgeEnabled",
    "tags",
    "webhook",
)


def get_all_projects(client):
    projects = []
    paginator = client.get_paginator("list_projects")
    for page in paginator.paginate():
        projects.extend(page["projects"])
    return projects


def get_project_details(client, names):
    return client.batch_get_projects(names=names).get("projects", [])


def resolve_branch(project):
    source_version = (project.get("sourceVersion") or "").strip()
    if source_version in ("main", "master"):
        return source_version
    return None


def patch_buildspec_text(buildspec: str, branch: str):
    """
    Surgical text replace only. No YAML load/dump — preserves formatting
    and every other command/line exactly as-is.
    """
    if OLD_SCOPE not in buildspec:
        return None, 0

    new_scope = f"BB_aistrike//BB_${{SERVICE_NAME}}_{branch}"
    count = buildspec.count(OLD_SCOPE)
    return OLD_SCOPE_RE.sub(new_scope, buildspec), count


def source_payload_for_buildspec_only(project, new_buildspec: str) -> dict:
    """
    Build the minimal update_project payload:
      name + source (existing source fields, buildspec replaced only)

    Never includes environment / compute / privileged / etc.
    """
    source = project.get("source") or {}
    # Keep source identity fields; only override buildspec.
    # Drop read-only / response-only keys if present.
    updated_source = {
        k: v
        for k, v in source.items()
        if k not in ("buildStatusConfig",)  # leave as-is if present; safe either way
    }
    updated_source["buildspec"] = new_buildspec

    payload = {
        "name": project["name"],
        "source": updated_source,
    }

    leaked = [k for k in FORBIDDEN_UPDATE_KEYS if k in payload]
    if leaked:
        raise RuntimeError(f"Refusing update; forbidden keys in payload: {leaked}")

    return payload


def process_project(client, project, dry_run, stats):
    name = project["name"]
    source = project.get("source") or {}
    buildspec = source.get("buildspec")

    if not buildspec:
        stats["no_inline"] += 1
        return

    if OLD_SCOPE not in buildspec:
        stats["no_match"] += 1
        return

    branch = resolve_branch(project)
    if branch not in ("main", "master"):
        print(
            f"[SKIP] {name} - has mend_26_06 but sourceVersion="
            f"{project.get('sourceVersion')!r} (not main/master)"
        )
        stats["unknown_branch"] += 1
        return

    new_buildspec, replacements = patch_buildspec_text(buildspec, branch)
    if not new_buildspec or replacements == 0:
        stats["no_change"] += 1
        return

    # Sanity: nothing else in the string changed except the scope token
    expected = buildspec.replace(OLD_SCOPE, f"BB_aistrike//BB_${{SERVICE_NAME}}_{branch}")
    if new_buildspec != expected:
        print(f"[ERROR] {name} - unexpected diff beyond scope replace")
        stats["error"] += 1
        return

    new_scope = f"BB_aistrike//BB_${{SERVICE_NAME}}_{branch}"
    print(f"{'[DRY RUN]' if dry_run else '[UPDATE]'} {name}")
    print(f"  sourceVersion: {branch}")
    print(f"  replacements:  {replacements}")
    print(f"  OLD scope:     {OLD_SCOPE}")
    print(f"  NEW scope:     {new_scope}")
    print("  untouched:     environment / privileged / computeType / env vars / VPC")

    if dry_run:
        stats["would_update"] += 1
        return

    payload = source_payload_for_buildspec_only(project, new_buildspec)
    client.update_project(**payload)
    stats["updated"] += 1


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Replace Mend mend_26_06 scope with main/master. "
            "Updates ONLY inline buildspec text — no other CodeBuild settings."
        )
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview only")
    parser.add_argument(
        "--all",
        action="store_true",
        help="Scan all projects (default: ais-use2-dev*, skip *common*)",
    )
    parser.add_argument(
        "--region",
        default=DEFAULT_REGION,
        help=f"AWS region (default: {DEFAULT_REGION})",
    )
    args = parser.parse_args()

    client = boto3.client("codebuild", region_name=args.region)
    all_projects = get_all_projects(client)

    if args.all:
        filtered = all_projects
    else:
        filtered = [
            p for p in all_projects
            if p.startswith(PREFIX) and SKIP_WORD not in p
        ]

    print(
        f"Scanning {len(filtered)} projects "
        f"({'DRY RUN' if args.dry_run else 'APPLY'})"
    )
    print(
        "Safety: update_project will be called with ONLY name + source.buildspec\n"
    )

    stats = {
        "no_inline": 0,
        "no_match": 0,
        "unknown_branch": 0,
        "no_change": 0,
        "error": 0,
        "updated": 0,
        "would_update": 0,
    }

    for i in range(0, len(filtered), 100):
        batch = filtered[i:i + 100]
        for project in get_project_details(client, batch):
            process_project(client, project, args.dry_run, stats)

    print("\n--- Summary ---")
    for k, v in stats.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
