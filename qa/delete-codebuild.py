import boto3
import sys

REGION = "us-east-2"

DRY_RUN = "--dry-run" in sys.argv

projects_to_delete = [
    "app-nonprod-ai-investigation-agents-v3",
    "app-nonprod-airisec-detection-ui",
    "app-nonprod-airisec-ui",
    "app-nonprod-alert-indexing-service-writeonly",
    "app-nonprod-aws-infra-sync-celery",
    "app-nonprod-graph-ingestion-service-writeonly"
]

client = boto3.client("codebuild", region_name=REGION)


def delete_project(name):
    if DRY_RUN:
        print(f"[DRY-RUN] Would delete: {name}")
        return

    try:
        client.delete_project(name=name)
        print(f"[DELETED] {name}")
    except client.exceptions.ResourceNotFoundException:
        print(f"[NOT FOUND] {name}")
    except Exception as e:
        print(f"[ERROR] {name}: {e}")


def main():
    print(f"{'[DRY-RUN MODE]' if DRY_RUN else '[EXECUTION MODE]'}")

    for project in projects_to_delete:
        delete_project(project)


if __name__ == "__main__":
    main()