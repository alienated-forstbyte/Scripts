#!/usr/bin/env python3

import boto3

PREFIX = "ais-use2-dev"
SUFFIX = "banyax"

# Optional explicit skip list
SKIP_PROJECTS = {
    "abc-pop-sa",
    "abc-pop-1-sa",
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
        if p.startswith(PREFIX) and p.endswith(SUFFIX)
    ]

    started = 0
    skipped = 0
    failed = 0

    for project_name in target_projects:
        if project_name in SKIP_PROJECTS:
            print(f"[SKIP] {project_name}: known exception")
            skipped += 1
            continue

        try:
            codebuild.start_build(projectName=project_name)
            print(f"[STARTED] {project_name}")
            started += 1
        except Exception as e:
            print(f"[FAILED] {project_name}: {e}")
            failed += 1

    print("\nSummary")
    print("-------")
    print(f"Projects matched : {len(target_projects)}")
    print(f"Builds started   : {started}")
    print(f"Skipped          : {skipped}")
    print(f"Failed           : {failed}")

if __name__ == "__main__":
    main()
