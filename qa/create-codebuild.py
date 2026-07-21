import boto3
import os
import sys

REGION = "us-east-2"
SERVICE_ROLE = "arn:aws:iam::785157631096:role/app-nonprod-codebuild-role"
PROJECT_FILE = "deployments.txt"
BUILDSPEC_PATH = "./buildspec.yaml"

VPC_ID = "vpc-046a4c09c48b33da3"
SUBNETS = ["subnet-001a610625f93c27c", "subnet-0fa9e72d995d88624", "subnet-0f2cda792ebe9603b"]
SECURITY_GROUPS = ["sg-00a8733dbe377611e"]

DRY_RUN = "--dry-run" in sys.argv

client = boto3.client("codebuild", region_name=REGION)


def read_buildspec(path):
    if not os.path.exists(path):
        raise Exception(f"Buildspec file not found: {path}")
    with open(path, "r") as f:
        return f.read()


def create_project(project_name, buildspec_content):
    full_project_name = f"app-nonprod-{project_name}"

    if DRY_RUN:
        print(f"""
[DRY-RUN] Would create CodeBuild project:
  Name: {full_project_name}
  Repo: https://bitbucket.org/aistrike/{project_name}
  Env:
    ENVIRONMENT=qa
    CLUSTERNAME=app-nonprod-eks
    SERVICE_NAME={project_name}
  VPC:
    {VPC_ID}
  Subnets:
    {SUBNETS}
  SG:
    {SECURITY_GROUPS}
""")
        return

    try:
        client.create_project(
            name=full_project_name,
            serviceRole=SERVICE_ROLE,
            source={
                "type": "BITBUCKET",
                "location": f"https://bitbucket.org/aistrike/{project_name}",
                "buildspec": buildspec_content,
                "auth": {
                    "type": "CODECONNECTIONS",
                    "resource": "arn:aws:codeconnections:us-east-2:785157631096:connection/e233cb13-2373-4304-97da-aabf8317a1b8"
                }
            },
            secondarySources=[
                {
                    "sourceIdentifier": "ci_cd",
                    "type": "BITBUCKET",
                    "location": "https://bitbucket.org/aistrike/ci-cd",
                    "auth": {
                        "type": "CODECONNECTIONS",
                        "resource": "arn:aws:codeconnections:us-east-2:785157631096:connection/e233cb13-2373-4304-97da-aabf8317a1b8"
                    }
                }
            ],
            artifacts={"type": "NO_ARTIFACTS"},
            environment={
                "type": "LINUX_CONTAINER",
                "image": "aws/codebuild/amazonlinux-x86_64-standard:6.0",
                "computeType": "BUILD_GENERAL1_SMALL",
                "privilegedMode": True,
                "environmentVariables": [
                    {"name": "ENVIRONMENT", "value": "qa"},
                    {"name": "CLUSTER_NAME", "value": "app-nonprod-eks"},
                    {"name": "SERVICE_NAME", "value": project_name},
                    {"name": "CODEARTIFACT_DOMAIN", "value": "aistrike"},
                    {"name": "CODEARTIFACT_REPO", "value": "maven-internal-dev"},
                    {"name": "DOMAIN_OWNER", "value": "311141538428"},
                    {"name": "AWS_ACCOUNT_ID", "value": "785157631096"}
                ]
            },
            vpcConfig={
                "vpcId": VPC_ID,
                "subnets": SUBNETS,
                "securityGroupIds": SECURITY_GROUPS
            },
            timeoutInMinutes=30
        )

        print(f"[SUCCESS] Created project: {full_project_name}")
        create_webhook(full_project_name)

    except client.exceptions.ResourceAlreadyExistsException:
        print(f"[SKIP] Project already exists: {full_project_name}")
    except Exception as e:
        print(f"[ERROR] {full_project_name}: {e}")


def create_webhook(project_name):
    if DRY_RUN:
        print(f"[DRY-RUN] Would create webhook for {project_name}")
        return

    try:
        client.create_webhook(
            projectName=project_name,
            filterGroups=[
                [
                    {"type": "EVENT", "pattern": "PUSH"},
                    {"type": "HEAD_REF", "pattern": "refs/heads/qa"}
                ]
            ]
        )
        print(f"[WEBHOOK] Enabled for {project_name}")
    except Exception as e:
        print(f"[WEBHOOK ERROR] {project_name}: {e}")


def main():
    if not os.path.exists(PROJECT_FILE):
        raise Exception(f"Project file not found: {PROJECT_FILE}")

    buildspec_content = read_buildspec(BUILDSPEC_PATH)

    with open(PROJECT_FILE, "r") as f:
        projects = [line.strip() for line in f if line.strip()]

    print(f"{'[DRY-RUN MODE]' if DRY_RUN else '[EXECUTION MODE]'}")

    for project in projects:
        create_project(project, buildspec_content)


if __name__ == "__main__":
    main()