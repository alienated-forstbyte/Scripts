import boto3
import json

REGION = "us-east-2"  # change if needed

ecr = boto3.client("ecr", region_name=REGION)

lifecycle_policy = {
    "rules": [
        {
            "rulePriority": 1,
            "description": "Keep only the 2 most recent images (by push timestamp)",
            "selection": {
                "tagStatus": "any",
                "countType": "imageCountMoreThan",
                "countNumber": 2
            },
            "action": {
                "type": "expire"
            }
        }
    ]
}

def apply_policy_to_all_repos():
    paginator = ecr.get_paginator("describe_repositories")

    for page in paginator.paginate():
        for repo in page["repositories"]:
            repo_name = repo["repositoryName"]

            print(f"Applying lifecycle policy to: {repo_name}")

            ecr.put_lifecycle_policy(
                repositoryName=repo_name,
                lifecyclePolicyText=json.dumps(lifecycle_policy)
            )

    print("Done.")

if __name__ == "__main__":
    apply_policy_to_all_repos()