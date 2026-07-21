import boto3
import sys

REGION = "us-east-2"
DRY_RUN = "--dry-run" in sys.argv

client = boto3.client("codebuild", region_name=REGION)


def list_all_projects():
    projects = []
    paginator = client.get_paginator("list_projects")

    for page in paginator.paginate():
        projects.extend(page["projects"])

    return projects


def get_project_details(names):
    details = []
    for i in range(0, len(names), 100):
        batch = names[i:i+100]
        resp = client.batch_get_projects(names=batch)
        details.extend(resp["projects"])
    return details


def update_clone_depth(project):
    name = project["name"]

    source = project.get("source", {})
    secondary_sources = project.get("secondarySources", [])

    # Update primary source
    if source.get("type") != "NO_SOURCE":
        source["gitCloneDepth"] = 1

    # Update secondary sources
    for src in secondary_sources:
        if src.get("type") != "NO_SOURCE":
            src["gitCloneDepth"] = 1

    if DRY_RUN:
        print(f"[DRY-RUN] Would update {name} → gitCloneDepth=1")
        return

    try:
        client.update_project(
            name=name,
            source=source,
            secondarySources=secondary_sources,
            artifacts=project["artifacts"],
            environment=project["environment"],
            serviceRole=project["serviceRole"],
            timeoutInMinutes=project.get("timeoutInMinutes", 60),
            vpcConfig=project.get("vpcConfig"),
            secondaryArtifacts=project.get("secondaryArtifacts", [])
        )

        print(f"[UPDATED] {name}")

    except Exception as e:
        print(f"[ERROR] {name}: {e}")


def main():
    print(f"{'[DRY-RUN MODE]' if DRY_RUN else '[EXECUTION MODE]'}")

    project_names = list_all_projects()
    print(f"Found {len(project_names)} projects")

    projects = get_project_details(project_names)

    for project in projects:
        update_clone_depth(project)


if __name__ == "__main__":
    main()