#!/usr/bin/env python3

import boto3

PREFIX = "ais-use2-dev"

LINES_TO_APPEND = """
      - aws eks update-kubeconfig --region $AWS_DEFAULT_REGION --name $CLUSTER_NAME-v1_34
      - yq -i ".spec.replicas = 0" "$CODEBUILD_SRC_DIR_ci_cd/k8s/$ENVIRONMENT/$AWS_DEFAULT_REGION/$CLUSTER_NAME/$SERVICE_NAME/deployment.yaml"
      - kubectl apply -f "$CODEBUILD_SRC_DIR_ci_cd/k8s/$ENVIRONMENT/$AWS_DEFAULT_REGION/$CLUSTER_NAME/$SERVICE_NAME/"
"""

codebuild = boto3.client("codebuild")

def get_all_projects():
    projects = []
    paginator = codebuild.get_paginator("list_projects")
    for page in paginator.paginate():
        projects.extend(page.get("projects", []))
    return projects

def main():
    projects = get_all_projects()
    abc_projects = [p for p in projects if p.startswith(PREFIX)]

    updated = 0
    skipped = 0

    for project_name in abc_projects:
        response = codebuild.batch_get_projects(names=[project_name])

        if project_name == "ais-use2-dev-alert-remediation-service" or project_name == "ais-use2-dev-alert-remediation-service-banyax":
            print(f"[SKIP] {project_name}: known exceptions")
            skipped += 1
            continue

        if not response["projects"]:
            continue

        project = response["projects"][0]
        source = project.get("source", {})
        buildspec = source.get("buildspec")

        # Skip file-based or default buildspecs
        if not buildspec or not buildspec.strip().startswith("version:"):
            print(f"[SKIP] {project_name}: not inline buildspec")
            skipped += 1
            continue

        new_buildspec = buildspec.rstrip() + "\n" + LINES_TO_APPEND

        codebuild.update_project(
            name=project_name,
            source={
                **source,
                "buildspec": new_buildspec
            }
        )

        print(f"[UPDATED] {project_name}")
        updated += 1

    print("\nSummary")
    print("-------")
    print(f"Updated inline buildspecs : {updated}")
    print(f"Skipped projects          : {skipped}")

if __name__ == "__main__":
    main()
