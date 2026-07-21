import boto3
import argparse
import yaml
import copy

PREFIX = "ais-use2-dev"
SKIP_WORD = "common"

# change this to the command you want
NEW_FIRST_LINE = "- sed -i '/<\\/profiles>/i        <profile>        <id>aistrike-maven-internal-dev</id>        <activation>        <activeByDefault>true</activeByDefault>        </activation>        <repositories>          <repository>            <id>aistrike-maven-internal-dev</id>            <url>https://aistrike-311141538428.d.codeartifact.us-east-2.amazonaws.com/maven/maven-internal-dev/</url>        </repository>        </repositories>        </profile>' /opt/maven/conf/settings.xml"


def get_codebuild_projects(client):
    projects = []
    paginator = client.get_paginator("list_projects")

    for page in paginator.paginate():
        projects.extend(page["projects"])

    return projects


def get_project_details(client, names):
    response = client.batch_get_projects(names=names)
    return response["projects"]


def update_project_buildspec(project, new_buildspec, dry_run):
    client = boto3.client("codebuild")

    if dry_run:
        print(f"[DRY RUN] Would update project: {project['name']}")
        return

    updated_source = copy.deepcopy(project["source"])
    updated_source["buildspec"] = new_buildspec

    client.update_project(
        name=project["name"],
        source=updated_source,
    )

    print(f"[UPDATED] {project['name']}")


def process_project(project, dry_run):
    name = project["name"]

    source = project.get("source", {})
    buildspec = source.get("buildspec")

    if not buildspec:
        print(f"[SKIP] {name} - no inline buildspec")
        return

    try:
        spec = yaml.safe_load(buildspec)
    except Exception as e:
        print(f"[ERROR] {name} - failed to parse buildspec: {e}")
        return

    commands = (
        spec.get("phases", {})
        .get("build", {})
        .get("commands", [])
    )

    if not commands:
        print(f"[SKIP] {name} - no build commands")
        return

    old = commands[0]
    spec["phases"]["build"]["commands"][0] = NEW_FIRST_LINE

    new_buildspec = yaml.safe_dump(spec, sort_keys=False)

    print(f"[CHANGE] {name}")
    print(f"  OLD: {old}")
    print(f"  NEW: {NEW_FIRST_LINE}")

    update_project_buildspec(project, new_buildspec, dry_run)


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

    # batch_get_projects limit = 100
    for i in range(0, len(filtered), 100):
        batch = filtered[i:i+100]
        projects = get_project_details(client, batch)

        for proj in projects:
            process_project(proj, args.dry_run)


if __name__ == "__main__":
    main()