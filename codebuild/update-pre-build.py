import boto3
import yaml
import copy

codebuild = boto3.client("codebuild")

COMMANDS_TO_APPEND = [
    '# CodeArtifact Config',
    'export CODEARTIFACT_AUTH_TOKEN=$(aws codeartifact get-authorization-token --domain "$CODEARTIFACT_DOMAIN" --domain-owner "$DOMAIN_OWNER" --region "$AWS_DEFAULT_REGION" --query authorizationToken --output text)',
    'export REPO_ENDPOINT=$(aws codeartifact get-repository-endpoint --domain "$CODEARTIFACT_DOMAIN" --domain-owner "$DOMAIN_OWNER" --repository "$CODEARTIFACT_REPO" --format maven --region "$AWS_DEFAULT_REGION" --query repositoryEndpoint --output text)',
    'mkdir -p ~/.m2',
    'echo "<settings><servers><server><id>codeartifact</id><username>aws</username><password>${CODEARTIFACT_AUTH_TOKEN}</password></server></servers><mirrors><mirror><id>codeartifact</id><name>CodeArtifact</name><url>${REPO_ENDPOINT}</url><mirrorOf>*</mirrorOf></mirror></mirrors></settings>" > ~/.m2/settings.xml'
]


def get_all_projects():
    projects = []
    paginator = codebuild.get_paginator('list_projects')

    for page in paginator.paginate():
        projects.extend(page['projects'])

    return projects


def should_modify(project_name):
    return project_name.startswith("ais-use2-dev") and "common" not in project_name


def append_commands(buildspec_str):
    buildspec = yaml.safe_load(buildspec_str)

    if "phases" not in buildspec:
        buildspec["phases"] = {}

    if "pre_build" not in buildspec["phases"]:
        buildspec["phases"]["pre_build"] = {"commands": []}

    if "commands" not in buildspec["phases"]["pre_build"]:
        buildspec["phases"]["pre_build"]["commands"] = []

    existing_commands = buildspec["phases"]["pre_build"]["commands"]

    # prevent duplicates
    for cmd in COMMANDS_TO_APPEND:
        if cmd not in existing_commands:
            existing_commands.append(cmd)

    return yaml.dump(buildspec, sort_keys=False, width=1000)


def update_project(project):
    name = project["name"]

    source = project["source"]

    if "buildspec" not in source:
        print(f"Skipping {name} (buildspec in repo)")
        return

    old_buildspec = source["buildspec"]
    new_buildspec = append_commands(old_buildspec)

    if old_buildspec == new_buildspec:
        print(f"Skipping {name} (already updated)")
        return

    print(f"Updating {name}")

    updated_source = copy.deepcopy(source)
    updated_source["buildspec"] = new_buildspec

    codebuild.update_project(
        name=name,
        source=updated_source,
        artifacts=project["artifacts"],
        environment=project["environment"],
        serviceRole=project["serviceRole"]
    )


def chunk_list(lst, size):
    for i in range(0, len(lst), size):
        yield lst[i:i + size]


def main():
    projects = get_all_projects()

    targets = [p for p in projects if should_modify(p)]

    print(f"Found {len(targets)} matching projects")

    for batch in chunk_list(targets, 100):
        response = codebuild.batch_get_projects(names=batch)
        details = response["projects"]

        for project in details:
            update_project(project)

if __name__ == "__main__":
    main()