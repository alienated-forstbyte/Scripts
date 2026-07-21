#!/usr/bin/env python3

import boto3
import argparse
import yaml
import copy

PREFIX = "ais-use2-dev"
SKIP_WORD = "common"

# 👉 define your two lines here
LINES_TO_APPEND = [
    "curl https://downloads.mend.io/cli/linux_amd64/mend -o /usr/local/bin/mend && chmod +x /usr/local/bin/mend",
    "mend image $AWS_ACCOUNT_ID.dkr.ecr.$AWS_DEFAULT_REGION.amazonaws.com/ais-use2-dev-$SERVICE_NAME-ecr:$IMAGE_TAG --local-pull -s \"BB_aistrike//BB_${SERVICE_NAME}_main\" | true"
]


def get_codebuild_projects(client):
    projects = []
    paginator = client.get_paginator("list_projects")

    for page in paginator.paginate():
        projects.extend(page["projects"])

    return projects


def get_project_details(client, names):
    response = client.batch_get_projects(names=names)
    return response["projects"]


def append_to_build_phase(buildspec_str):
    try:
        spec = yaml.safe_load(buildspec_str)
    except Exception as e:
        return None, f"YAML parse error: {e}"

    if not spec:
        spec = {}

    # Ensure structure exists
    if "phases" not in spec:
        spec["phases"] = {}

    if "build" not in spec["phases"]:
        spec["phases"]["build"] = {}

    if "commands" not in spec["phases"]["build"]:
        spec["phases"]["build"]["commands"] = []

    commands = spec["phases"]["build"]["commands"]

    # Idempotent append
    added = False
    for line in LINES_TO_APPEND:
        if line not in commands:
            commands.append(line)
            added = True

    if not added:
        return buildspec_str, "no_change"

    new_buildspec = yaml.safe_dump(spec, sort_keys=False)
    return new_buildspec, None


def update_project(project, new_buildspec, dry_run):
    name = project["name"]

    if dry_run:
        print(f"[DRY RUN] Would update: {name}")
        return

    updated_source = copy.deepcopy(project["source"])
    updated_source["buildspec"] = new_buildspec

    boto3.client("codebuild").update_project(
        name=name,
        source=updated_source
    )

    print(f"[UPDATED] {name}")


def process_project(project, dry_run):
    name = project["name"]
    source = project.get("source", {})
    buildspec = source.get("buildspec")

    if not buildspec:
        print(f"[SKIP] {name} - no inline buildspec")
        return

    new_buildspec, status = append_to_build_phase(buildspec)

    if status == "no_change":
        print(f"[SKIP] {name} - already contains lines")
        return

    if new_buildspec is None:
        print(f"[ERROR] {name} - {status}")
        return

    print(f"[MODIFY] {name}")
    update_project(project, new_buildspec, dry_run)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    client = boto3.client("codebuild")

    all_projects = get_codebuild_projects(client)

    filtered = [
        p for p in all_projects
        if p.startswith(PREFIX) and SKIP_WORD not in p
    ]

    print(f"Found {len(filtered)} matching projects")

    for i in range(0, len(filtered), 100):
        batch = filtered[i:i + 100]
        projects = get_project_details(client, batch)

        for project in projects:
            process_project(project, args.dry_run)


if __name__ == "__main__":
    main()