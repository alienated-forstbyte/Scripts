#!/usr/bin/env python3

import boto3

# --------------------
# CONFIGURATION
# --------------------
DRY_RUN = False  # Set to False to actually update projects

SKIP_PREFIXES = ("common",)
SKIP_PROJECTS = {
    "playbook-response-actions",
}

NEW_CLUSTER_NAME = "ais-core-stage-1feb-v1_34"

codebuild = boto3.client("codebuild", region_name="ap-south-1")


def get_all_projects():
    projects = []
    paginator = codebuild.get_paginator("list_projects")
    for page in paginator.paginate():
        projects.extend(page.get("projects", []))
    return projects


def should_skip(project_name: str) -> bool:
    if project_name.startswith(SKIP_PREFIXES):
        return True
    if project_name in SKIP_PROJECTS:
        return True
    return False


def remove_last_three_lines(buildspec: str) -> str:
    lines = buildspec.rstrip().splitlines()

    if len(lines) < 3:
        raise ValueError("Buildspec has fewer than 3 lines")

    return "\n".join(lines[:-1]) + "\n"


def update_cluster_env(env_vars):
    """
    Returns (updated_env_vars, found_cluster_name)
    """
    found = False

    for env in env_vars:
        if env["name"] == "CLUSTER_NAME":
            env["value"] = NEW_CLUSTER_NAME
            found = True

    return env_vars, found


def main():
    projects = get_all_projects()

    updated = 0
    skipped = 0
    failed = 0
    dry_run_hits = 0

    for project_name in projects:
        if should_skip(project_name):
            print(f"[SKIP] {project_name}: skip rule matched")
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
            print(f"[SKIP] {project_name}: not inline buildspec")
            skipped += 1
            continue

        environment = project["environment"]
        env_vars = environment.get("environmentVariables", [])

        env_vars, has_cluster_name = update_cluster_env(env_vars)

        if not has_cluster_name:
            print(f"[SKIP] {project_name}: CLUSTER_NAME not defined")
            skipped += 1
            continue

        try:
            new_buildspec = remove_last_three_lines(buildspec)
        except Exception as e:
            print(f"[ERROR] {project_name}: {e}")
            failed += 1
            continue

        environment["environmentVariables"] = env_vars

        if DRY_RUN:
            print(f"[DRY-RUN] Would update: {project_name}")
            dry_run_hits += 1
            continue

        codebuild.update_project(
            name=project_name,
            source={
                **source,
                "buildspec": new_buildspec
            },
            environment=environment
        )

        print(f"[UPDATED] {project_name}")
        updated += 1

    print("\nSummary")
    print("-------")
    print(f"Dry-run matches           : {dry_run_hits}")
    print(f"Updated inline buildspecs : {updated}")
    print(f"Skipped projects          : {skipped}")
    print(f"Failed projects           : {failed}")


if __name__ == "__main__":
    main()
