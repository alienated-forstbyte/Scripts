#!/usr/bin/env python3

import boto3

# --------------------
# CONFIG
# --------------------
DRY_RUN = False
SKIP_PREFIX = "common"

MARKER_TEXT = "aws eks update-kubeconfig --region $AWS_DEFAULT_REGION --name $CLUSTER_NAME-v1_34"

FAILED_STATUSES = {"FAILED", "FAULT", "TIMED_OUT", "STOPPED"}

codebuild = boto3.client("codebuild", region_name="us-east-2")


def get_all_projects():
    projects = []
    paginator = codebuild.get_paginator("list_projects")
    for page in paginator.paginate():
        projects.extend(page.get("projects", []))
    return projects


def get_last_build_status(project_name):
    """
    Returns the status of the most recent build for a project.
    Returns None if the project has no builds.
    """
    builds = codebuild.list_builds_for_project(
        projectName=project_name,
        sortOrder="DESCENDING"
    ).get("ids", [])

    if not builds:
        return None

    build_info = codebuild.batch_get_builds(ids=builds)["builds"]
    if not build_info:
        return None

    return build_info[0].get("buildStatus")


def main():
    projects = get_all_projects()

    triggered = 0
    skipped = 0
    dry_run_hits = 0
    failed_only_hits = 0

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

        # NEW: check last build status
        last_status = get_last_build_status(project_name)
        if last_status not in FAILED_STATUSES:
            skipped += 1
            continue

        failed_only_hits += 1

        if DRY_RUN:
            print(f"[DRY-RUN] Would re-trigger failed build: {project_name} (last status: {last_status})")
            dry_run_hits += 1
            continue

        codebuild.start_build(projectName=project_name)
        print(f"[RE-TRIGGERED] {project_name} (last status: {last_status})")
        triggered += 1

    print("\nSummary")
    print("-------")
    print(f"Failed-build matches : {failed_only_hits}")
    print(f"Dry-run matches      : {dry_run_hits}")
    print(f"Triggered builds    : {triggered}")
    print(f"Skipped             : {skipped}")


if __name__ == "__main__":
    main()
