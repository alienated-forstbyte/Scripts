#!/usr/bin/env python3

import boto3

# --------------------
# CONFIGURATION
# --------------------
DRY_RUN = True  # Set to False to actually update projects
SKIP_PREFIX = "common"

LINES_TO_APPEND = """
      - aws eks update-kubeconfig --region $AWS_DEFAULT_REGION --name $CLUSTER_NAME-v1_34
      - yq -i ".spec.replicas = 0" "$CODEBUILD_SRC_DIR_ci_cd/k8s/$ENVIRONMENT/$AWS_DEFAULT_REGION/$CLUSTER_NAME/$SERVICE_NAME/deployment.yaml"
      - kubectl apply -f "$CODEBUILD_SRC_DIR_ci_cd/k8s/$ENVIRONMENT/$AWS_DEFAULT_REGION/$CLUSTER_NAME/$SERVICE_NAME/"
"""

codebuild = boto3.client("codebuild", region_name= "ap-south-1")


def get_all_projects():
    projects = []
    paginator = codebuild.get_paginator("list_projects")
    for page in paginator.paginate():
        projects.extend(page.get("projects", []))
    return projects


def main():
    projects = get_all_projects()

    updated = 0
    skipped = 0
    dry_run_hits = 0

    for project_name in projects:
        # Skip projects starting with "common"
        if project_name.startswith(SKIP_PREFIX):
            print(f"[SKIP] {project_name}: common prefix")
            skipped += 1
            continue

        response = codebuild.batch_get_projects(names=[project_name])
        if not response["projects"]:
            skipped += 1
            continue

        project = response["projects"][0]
        source = project.get("source", {})
        buildspec = source.get("buildspec")

        # Only inline buildspecs
        if not buildspec or not buildspec.strip().startswith("version:"):
            print(f"[SKIP] {project_name}: not inline buildspec")
            skipped += 1
            continue

        # Avoid double-append
        if LINES_TO_APPEND.strip() in buildspec:
            print(f"[SKIP] {project_name}: already contains lines")
            skipped += 1
            continue

        new_buildspec = buildspec.rstrip() + "\n" + LINES_TO_APPEND

        if DRY_RUN:
            print(f"[DRY-RUN] Would update: {project_name}")
            dry_run_hits += 1
            continue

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
    print(f"Dry-run matches           : {dry_run_hits}")
    print(f"Updated inline buildspecs : {updated}")
    print(f"Skipped projects          : {skipped}")


if __name__ == "__main__":
    main()
