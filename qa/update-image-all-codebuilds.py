import boto3

OLD_IMAGE = "aws/codebuild/amazonlinux-x86_64-standard:6.0"
NEW_IMAGE = "aws/codebuild/amazonlinux-x86_64-standard:5.0"

client = boto3.client("codebuild")


def update_image_only(project_name):
    project = client.batch_get_projects(names=[project_name])["projects"][0]

    env = project["environment"]

    if env["image"] != OLD_IMAGE:
        return False

    print(f"Updating image for {project_name}")

    # Clone existing environment and only change image
    new_env = dict(env)
    new_env["image"] = NEW_IMAGE

    client.update_project(
        name=project_name,
        environment=new_env
    )

    return True


def main():
    paginator = client.get_paginator("list_projects")
    updated = 0

    for page in paginator.paginate():
        for project_name in page["projects"]:
            try:
                if update_image_only(project_name):
                    updated += 1
            except Exception as e:
                print(f"Error updating {project_name}: {e}")

    print(f"\nUpdated {updated} project(s)")


if __name__ == "__main__":
    main()