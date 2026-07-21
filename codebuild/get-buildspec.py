#!/usr/bin/env python3

import boto3

PREFIX = "ais-use2-dev"   # required prefix
SKIP_SUFFIX = "-cb"      # suffix to skip

codebuild = boto3.client("codebuild")

def get_all_projects():
    projects = []
    paginator = codebuild.get_paginator("list_projects")
    for page in paginator.paginate():
        projects.extend(page.get("projects", []))
    return projects

def main():
    projects = get_all_projects()

    print(f"Total CodeBuild projects found: {len(projects)}\n")

    matched = [
        p for p in projects
        if p.startswith(PREFIX) and not p.endswith(SKIP_SUFFIX)
    ]

    if not matched:
        print("❌ No projects matched the criteria")
        return

    print("Matching projects:")
    for p in matched:
        print(f"  ✔ {p}")

    print(f"\nMatched count: {len(matched)}")

if __name__ == "__main__":
    main()
