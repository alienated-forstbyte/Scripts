#!/usr/bin/env python3

import boto3

# --------------------
# CONFIGURATION
# --------------------
DRY_RUN = False  # Set to False to apply changes

REGION = "ap-south-1"

# Skip rules
SKIP_PREFIXES = ("common")
SKIP_PROJECTS = {
    "playbook-response-actions",
}

OLD_LINE = (
    '- yq -i ".spec.replicas = 0" "$CODEBUILD_SRC_DIR_ci_cd/k8s/$ENVIRONMENT/$AWS_DEFAULT_REGION/$CLUSTER_NAME-v1_34/$SERVICE_NAME/deployment.yaml" \n      - yq -i ".spec.template.spec.containers[0].image = \\"$AWS_ACCOUNT_ID.dkr.ecr.$AWS_DEFAULT_REGION.amazonaws.com/$SERVICE_NAME:$IMAGE_TAG\\"" "$CODEBUILD_SRC_DIR_cicd/k8s/$ENVIRONMENT/$AWS_DEFAULT_REGION/$CLUSTER_NAME-v1_34/$SERVICE_NAME/deployment.yaml"'    
)

NEW_LINE = (
    '- yq -i ".spec.replicas = 0" "$CODEBUILD_SRC_DIR_ci_cd/k8s/$ENVIRONMENT/$AWS_DEFAULT_REGION/$CLUSTER_NAME-v1_34/$SERVICE_NAME/deployment.yaml" \n      - yq -i ".spec.template.spec.containers[0].image = \\"$AWS_ACCOUNT_ID.dkr.ecr.$AWS_DEFAULT_REGION.amazonaws.com/$SERVICE_NAME:$IMAGE_TAG\\"" "$CODEBUILD_SRC_DIR_ci_cd/k8s/$ENVIRONMENT/$AWS_DEFAULT_REGION/$CLUSTER_NAME-v1_34/$SERVICE_NAME/deployment.yaml"'    
)

# --------------------
# AWS CLIENT
# --------------------
codebuild = boto3.client("codebuild", region_name=REGION)


# --------------------
# HELPERS
# --------------------
def should_skip(project_name: str) -> bool:
    return project_name.startswith(SKIP_PREFIXES) or project_name in SKIP_PROJECTS


def replace_last_occurrence(text: str, old: str, new: str) -> str:
    idx = text.rfind(old)
    if idx == -1:
        return text
    return text[:idx] + new + text[idx + len(old):]


def get_all_projects():
    paginator = codebuild.get_paginator("list_projects")
    projects = []
    for page in paginator.paginate():
        projects.extend(page["projects"])
    return projects


# --------------------
# MAIN
# --------------------
def main():
    projects = get_all_projects()

    updated = 0
    skipped = 0
    dry_hits = 0

    for project_name in projects:
        if should_skip(project_name):
            print(f"[SKIP] {project_name}: skip rule")
            skipped += 1
            continue

        resp = codebuild.batch_get_projects(names=[project_name])
        if not resp["projects"]:
            skipped += 1
            continue

        project = resp["projects"][0]
        source = project.get("source", {})
        buildspec = source.get("buildspec")

        # Inline buildspecs only
        if not buildspec or "version:" not in buildspec:
            print(f"[SKIP] {project_name}: repo-based buildspec")
            skipped += 1
            continue

        # Must contain at least one occurrence
        if buildspec.count(OLD_LINE) == 0:
            print(f"[SKIP] {project_name}: target line not found")
            skipped += 1
            continue

        new_buildspec = replace_last_occurrence(buildspec, OLD_LINE, NEW_LINE)

        if new_buildspec == buildspec:
            print(f"[SKIP] {project_name}: no change")
            skipped += 1
            continue

        if DRY_RUN:
            print(f"[DRY-RUN] Would update: {project_name}")
            dry_hits += 1
            continue

        codebuild.update_project(
            name=project_name,
            source={
                **source,
                "buildspec": new_buildspec,
            },
        )

        print(f"[UPDATED] {project_name}")
        updated += 1

    print("\nSummary")
    print("-------")
    print(f"Dry-run matches           : {dry_hits}")
    print(f"Updated projects          : {updated}")
    print(f"Skipped projects          : {skipped}")


if __name__ == "__main__":
    main()
