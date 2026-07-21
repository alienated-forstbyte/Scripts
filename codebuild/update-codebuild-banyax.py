#!/usr/bin/env python3

import boto3

PREFIX = "ais-use2-dev"
SUFFIX = "banyax"

# Explicit exceptions (same style as your example)
SKIP_PROJECTS = {
    "abc-pop-sa",
    "abc-pop-1-sa",
}

LINES_TO_APPEND = """ """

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
        if p.startswith(PREFIX) and p.endswith(SUFFIX)
    ]

    updated = 0
    skipped = 0

    for project_name in target_projects:
        if project_name in SKIP_PROJECTS:
            print(f"[SKIP] {project_name}: known exception")
            skipped += 1
            continue

        response = codebuild.batch_get_projects(names=[project_name])

        if not response["projects"]:
            continue

        project = response["projects"][0]
        source = project.get("source", {})
        buildspec = source.get("buildspec")

        # Skip file-based or default buildspecs
        if not buildspec or not buildspec.strip().startswith("version:"):
            print(f"[SKIP] {project_name}: not inline buildspec")
            skipped += 1
            continue

        lines = buildspec.rstrip().splitlines()

        if len(lines) < 4:
            print(f"[SKIP] {project_name}: buildspec too short")
            skipped += 1
            continue

        # Remove last 3 lines
        new_lines = lines[:-4]

        # Append new 3 lines
        new_lines.append(LINES_TO_APPEND.rstrip())

        new_buildspec = "\n".join(new_lines) + "\n"

        codebuild.update_project(
            name=project_name,
            source={
                **source,
                "buildspec": new_buildspec
            }
        )

        print(f"[UPDATED] {project_name}")
        updated += 1

    print("\nSummary")
    print("-------")
    print(f"Updated inline buildspecs : {updated}")
    print(f"Skipped projects          : {skipped}")

if __name__ == "__main__":
    main()
