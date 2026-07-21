#!/usr/bin/env python3

import boto3
import yaml
import copy
import argparse

def get_all_projects(client):
    projects = []
    paginator = client.get_paginator("list_projects")

    for page in paginator.paginate():
        projects.extend(page["projects"])

    return projects


def get_project_details(client, names):
    response = client.batch_get_projects(names=names)
    return response.get("projects", [])


def update_buildspec(buildspec_str):
    try:
        spec = yaml.safe_load(buildspec_str)
    except Exception as e:
        return None, f"YAML parse error: {e}"

    if not spec:
        return buildspec_str, "no_change"

    commands = spec.get("phases", {}).get("build", {}).get("commands", [])

    if not commands:
        return buildspec_str, "no_change"

    updated = False
    new_commands = []

    for cmd in commands:
        if "mend image" in cmd and "| true" in cmd:
            new_cmd = cmd.replace("||| true", "|| true")
            new_commands.append(new_cmd)
            updated = True
        else:
            new_commands.append(cmd)

    if not updated:
        return buildspec_str, "no_change"

    spec["phases"]["build"]["commands"] = new_commands

    return yaml.safe_dump(spec, sort_keys=False), None


def update_project(client, project, new_buildspec, dry_run, old_buildspec):
    name = project["name"]

    if dry_run:
        print(f"\n[DRY RUN] {name}")
        print("---- BEFORE ----")
        print(old_buildspec)
        print("---- AFTER -----")
        print(new_buildspec)
        return

    updated_source = copy.deepcopy(project["source"])
    updated_source["buildspec"] = new_buildspec

    client.update_project(
        name=name,
        source=updated_source
    )

    print(f"[UPDATED] {name}")


def process_project(client, project, dry_run):
    name = project["name"]
    source = project.get("source", {})
    buildspec = source.get("buildspec")

    if not buildspec:
        print(f"[SKIP] {name} - no inline buildspec")
        return

    new_buildspec, status = update_buildspec(buildspec)

    if status == "no_change":
        print(f"[SKIP] {name} - no matching line")
        return

    if new_buildspec is None:
        print(f"[ERROR] {name} - {status}")
        return

    print(f"[MODIFY] {name}")
    update_project(client, project, new_buildspec, dry_run, buildspec)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without applying")
    args = parser.parse_args()

    client = boto3.client("codebuild")

    all_projects = get_all_projects(client)

    print(f"Found {len(all_projects)} projects")

    for i in range(0, len(all_projects), 100):
        batch = all_projects[i:i + 100]
        projects = get_project_details(client, batch)

        for project in projects:
            process_project(client, project, args.dry_run)


if __name__ == "__main__":
    main()