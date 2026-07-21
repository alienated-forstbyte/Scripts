import boto3

codebuild = boto3.client("codebuild")

NEW_ENV_VARS = [
    {
        "name": "MEND_EMAIL",
        "value": "cli_mend@aistrike.com",
        "type": "PLAINTEXT"
    },
    {
        "name": "MEND_URL",
        "value": "https://saas.mend.io",
        "type": "PLAINTEXT"
    },
    {
        "name": "MEND_USER_KEY",
        "value": "24028ab732374be798cffbc3b99741ba04a1a549c8b84be893d503db8ed8f183",
        "type": "PLAINTEXT"
    }
]


def get_all_projects():
    projects = []
    paginator = codebuild.get_paginator("list_projects")

    for page in paginator.paginate():
        projects.extend(page["projects"])

    return projects


def merge_env_vars(existing, new):
    existing_names = {v["name"] for v in existing}

    merged = existing.copy()

    for var in new:
        if var["name"] not in existing_names:
            merged.append(var)

    return merged


def update_project(project_name):
    project = codebuild.batch_get_projects(names=[project_name])["projects"][0]

    env = project["environment"]
    existing_vars = env.get("environmentVariables", [])

    updated_vars = merge_env_vars(existing_vars, NEW_ENV_VARS)

    if existing_vars == updated_vars:
        print(f"Skipping {project_name} (already configured)")
        return

    print(f"Updating {project_name}")

    codebuild.update_project(
        name=project_name,
        description=project.get("description", ""),
        source=project["source"],
        artifacts=project["artifacts"],
        environment={
            "type": env["type"],
            "image": env["image"],
            "computeType": env["computeType"],
            "environmentVariables": updated_vars,
            "privilegedMode": env.get("privilegedMode", True),
            "imagePullCredentialsType": env.get("imagePullCredentialsType", "CODEBUILD")
        },
        serviceRole=project["serviceRole"]
    )


def main():
    projects = get_all_projects()

    print(f"Found {len(projects)} CodeBuild projects")

    for project in projects:
        update_project(project)


if __name__ == "__main__":
    main()