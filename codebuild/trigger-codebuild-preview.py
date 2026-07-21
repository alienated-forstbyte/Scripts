#!/usr/bin/env python3

import boto3
import os

# --------------------
# CONFIG
# --------------------
DRY_RUN = False
SKIP_PREFIX = "common"

# Must exactly match what you appended
MARKER_TEXT = "aws eks update-kubeconfig --region $AWS_DEFAULT_REGION --name $CLUSTER_NAME-v1_34"

codebuild = boto3.client("codebuild", region_name="ap-south-1")


def get_all_projects():
    projects = []
    paginator = codebuild.get_paginator("list_projects")
    for page in paginator.paginate():
        projects.extend(page.get("projects", []))
    return projects


def main():
    projects = get_all_projects()

    triggered = 0
    skipped = 0
    dry_run_hits = 0

    for project_name in projects:
        if project_name.startswith(SKIP_PREFIX):
            skipped += 1
            continue

        response = codebuild.batch_get_projects(names=[project_name])
        if not response["projects"]:
            skipped += 1
            continue

        project = response["projects"][0]
        source = project.get("source", {})
        buildspec = source.get("buildspec")

        # Only inline buildspecs
        if not buildspec or not buildspec.strip().startswith("version:"):
            skipped += 1
            continue

        # Only trigger projects that were updated
        if MARKER_TEXT not in buildspec:
            skipped += 1
            continue

        if DRY_RUN:
            print(f"[DRY-RUN] Would trigger build: {project_name}")
            dry_run_hits += 1
            continue

        codebuild.start_build(projectName=project_name)
        print(f"[TRIGGERED] {project_name}")
        triggered += 1

    print("\nSummary")
    print("-------")
    print(f"Dry-run matches : {dry_run_hits}")
    print(f"Triggered builds: {triggered}")
    print(f"Skipped         : {skipped}")


if __name__ == "__main__":
    main()
