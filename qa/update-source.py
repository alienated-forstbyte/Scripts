import boto3
import os
import sys

REGION = "us-east-2"
PROJECT_FILE = "deployments.txt"

DRY_RUN = "--dry-run" in sys.argv

client = boto3.client("codebuild", region_name=REGION)


def read_projects(file_path):
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"{file_path} not found")

    with open(file_path, "r") as f:
        return [line.strip() for line in f if line.strip()]


def update_project(project_name):
    full_name = f"app-nonprod-{project_name}"

    if DRY_RUN:
        print(f"[DRY-RUN] Would update sourceVersion=qa for {full_name}")
        return

    try:
        client.update_project(
            name=full_name,
            sourceVersion="qa"
        )
        print(f"[UPDATED] {full_name} → sourceVersion=qa")

    except client.exceptions.ResourceNotFoundException:
        print(f"[NOT FOUND] {full_name}")
    except Exception as e:
        print(f"[ERROR] {full_name}: {e}")


def main():
    print(f"{'[DRY-RUN MODE]' if DRY_RUN else '[EXECUTION MODE]'}")

    try:
        projects = read_projects(PROJECT_FILE)
    except Exception as e:
        print(f"Failed to read file: {e}")
        sys.exit(1)

    for project in projects:
        update_project(project)


if __name__ == "__main__":
    main()