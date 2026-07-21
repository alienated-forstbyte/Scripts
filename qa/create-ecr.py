import boto3
import os
import sys

REGION = "us-east-2"
ECR_PREFIX = "app-nonprod"
INPUT_FILE = "deployments.txt"

DRY_RUN = "--dry-run" in sys.argv

ecr = boto3.client("ecr", region_name=REGION)


def normalize(name: str) -> str:
    return name.strip().lower().replace("_", "-")


def read_services(file_path):
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"{file_path} not found")

    with open(file_path, "r") as f:
        return [line.strip() for line in f if line.strip()]


def create_repo(service_name):
    repo_name = f"{ECR_PREFIX}-{service_name}-ecr"

    if DRY_RUN:
        print(f"[DRY-RUN] Would create ECR repo: {repo_name}")
        return

    try:
        ecr.create_repository(
            repositoryName=repo_name,
            imageScanningConfiguration={"scanOnPush": True},
            imageTagMutability="MUTABLE",
            tags=[
                {"Key": "Environment", "Value": "qa"},
                {"Key": "Service", "Value": service_name}
            ]
        )
        print(f"[CREATED] {repo_name}")

    except ecr.exceptions.RepositoryAlreadyExistsException:
        print(f"[EXISTS] {repo_name}")

    except Exception as e:
        print(f"[ERROR] {repo_name}: {e}")


def main():
    try:
        services = read_services(INPUT_FILE)
    except Exception as e:
        print(f"Failed to read input file: {e}")
        sys.exit(1)

    print(f"{'[DRY-RUN MODE]' if DRY_RUN else '[EXECUTION MODE]'}")

    for svc in services:
        normalized = normalize(svc)
        create_repo(normalized)


if __name__ == "__main__":
    main()