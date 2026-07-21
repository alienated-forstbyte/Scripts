#!/usr/bin/env python3

import boto3

PREFIX = "ais-use2-dev"
SKIP_SUFFIX = "-cb"

# Explicit project-level skips
SKIP_PROJECTS = {
    "ais-use2-dev-alert-remediation-service",
    "ais-use2-dev-auth-management-service",
    "ais-use2-dev-iam-service",
    "ais-use2-dev-unified-connector-service"
}

codebuild = boto3.client("codebuild")

def get_all_projects():
    projects = []
    paginator = codebuild.get_paginator("list_projects")
    for page in paginator.paginate():
        projects.extend(page.get("projects", []))
    return projects

def main():
    projects = get_all_projects()

    target_projects = [
        p for p in projects
        if p.startswith(PREFIX)
        and not p.endswith(SKIP_SUFFIX)
        and p not in SKIP_PROJECTS
    ]

    updated = 0
    skipped = 0

    for project_name in target_projects:
        resp = codebuild.batch_get_projects(names=[project_name])

        if not resp["projects"]:
            continue

        project = resp["projects"][0]
        source = project.get("source", {})
        buildspec = source.get("buildspec")

        # Only inline buildspecs
        if not buildspec or not buildspec.strip().startswith("version:"):
            print(f"[SKIP] {project_name}: not inline buildspec")
            skipped += 1
            continue

        lines = buildspec.rstrip().splitlines()

        if len(lines) <= 3:
            print(f"[SKIP] {project_name}: buildspec too short")
            skipped += 1
            continue

        # Remove last 3 lines
        new_lines = lines[:-3]
        new_buildspec = "\n".join(new_lines) + "\n"

        codebuild.update_project(
            name=project_name,
            source={
                **source,
                "buildspec": new_buildspec,
            },
        )

        print(f"[UPDATED] {project_name}")
        updated += 1

    print("\nSummary")
    print("-------")
    print(f"Updated projects : {updated}")
    print(f"Skipped projects : {skipped}")

if __name__ == "__main__":
    main()
