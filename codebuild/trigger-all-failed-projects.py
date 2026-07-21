#!/usr/bin/env python3

import boto3

FAILED_STATUSES = {"FAILED", "FAULT", "TIMED_OUT", "STOPPED"}

codebuild = boto3.client("codebuild")


def get_all_projects():
    paginator = codebuild.get_paginator("list_projects")
    projects = []

    for page in paginator.paginate():
        projects.extend(page.get("projects", []))

    return projects


def get_last_build_status(project_name):

    response = codebuild.list_builds_for_project(
        projectName=project_name,
        sortOrder="DESCENDING"
    )

    builds = response.get("ids", [])

    if not builds:
        return None

    # first build is the most recent
    build = codebuild.batch_get_builds(ids=[builds[0]])["builds"]

    if not build:
        return None

    return build[0]["buildStatus"]

def main():

    projects = get_all_projects()

    triggered = 0
    skipped = 0

    for project in projects:

        status = get_last_build_status(project)

        if status in FAILED_STATUSES:

            print(f"Re-triggering {project} (last status: {status})")

            codebuild.start_build(projectName=project)

            triggered += 1

        else:
            skipped += 1

    print("\nSummary")
    print("-------")
    print(f"Triggered builds : {triggered}")
    print(f"Skipped          : {skipped}")


if __name__ == "__main__":
    main()