#!/usr/bin/env python3

import boto3
import copy

codebuild = boto3.client("codebuild")

SEARCH = "</profiles>"
REPLACE = "<\\/profiles>"


def get_all_projects():
    paginator = codebuild.get_paginator("list_projects")
    projects = []

    for page in paginator.paginate():
        projects.extend(page["projects"])

    return projects


def chunk(lst, size):
    for i in range(0, len(lst), size):
        yield lst[i:i + size]


def update_project(project):

    name = project["name"]
    source = project.get("source", {})

    buildspec = source.get("buildspec")

    # skip repo buildspec
    if not buildspec:
        print(f"Skipping {name} (buildspec in repo)")
        return False

    if SEARCH not in buildspec:
        print(f"Skipping {name} (pattern not found)")
        return False

    new_buildspec = buildspec.replace(SEARCH, REPLACE)

    updated_source = copy.deepcopy(source)
    updated_source["buildspec"] = new_buildspec

    codebuild.update_project(
        name=name,
        source=updated_source,
        artifacts=project["artifacts"],
        environment=project["environment"],
        serviceRole=project["serviceRole"]
    )

    print(f"Updated {name}")

    return True


def main():

    projects = get_all_projects()

    print(f"Found {len(projects)} projects")

    updated = 0
    skipped = 0

    for batch in chunk(projects, 100):

        response = codebuild.batch_get_projects(names=batch)

        for project in response["projects"]:
            if update_project(project):
                updated += 1
            else:
                skipped += 1

    print("\nSummary")
    print("-------")
    print(f"Updated : {updated}")
    print(f"Skipped : {skipped}")


if __name__ == "__main__":
    main()