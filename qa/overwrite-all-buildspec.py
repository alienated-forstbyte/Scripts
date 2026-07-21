import boto3
import sys
import os

REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-2")
BUILD_SPEC_PATH = "./buildspec.yaml"

def load_buildspec(path):
    if not os.path.exists(path):
        print(f"ERROR: buildspec file not found at {path}")
        sys.exit(1)

    with open(path, "r") as f:
        return f.read()

def get_all_projects(client):
    projects = []
    next_token = None

    while True:
        if next_token:
            resp = client.list_projects(nextToken=next_token)
        else:
            resp = client.list_projects()

        projects.extend(resp.get("projects", []))
        next_token = resp.get("nextToken")

        if not next_token:
            break

    return projects

def update_project(client, project_name, buildspec):
    try:
        # fetch existing config
        resp = client.batch_get_projects(names=[project_name])
        projects = resp.get("projects", [])

        if not projects:
            print(f"[WARN] Project not found: {project_name}")
            return

        project = projects[0]

        # update only buildspec
        client.update_project(
            name=project_name,
            source={
                **project["source"],
                "buildspec": buildspec
            }
        )

        print(f"[SUCCESS] Updated: {project_name}")

    except Exception as e:
        print(f"[ERROR] Failed: {project_name} → {str(e)}")

def main():
    client = boto3.client("codebuild", region_name=REGION)

    buildspec = load_buildspec(BUILD_SPEC_PATH)
    projects = get_all_projects(client)

    print(f"Found {len(projects)} projects")

    for project_name in projects:
        update_project(client, project_name, buildspec)

if __name__ == "__main__":
    main()