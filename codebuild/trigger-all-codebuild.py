import boto3

codebuild = boto3.client("codebuild")


def get_all_projects():
    paginator = codebuild.get_paginator("list_projects")
    projects = []

    for page in paginator.paginate():
        projects.extend(page["projects"])

    return projects


def should_trigger(name):
    return name.startswith("ais-use2-dev") and "common" not in name


def trigger_build(project_name):
    try:
        response = codebuild.start_build(projectName=project_name)
        build_id = response["build"]["id"]
        print(f"Triggered {project_name} → {build_id}")
    except Exception as e:
        print(f"Failed {project_name}: {e}")


def main():
    projects = get_all_projects()

    targets = [p for p in projects if should_trigger(p)]

    print(f"Triggering {len(targets)} projects\n")

    for project in targets:
        trigger_build(project)


if __name__ == "__main__":
    main()