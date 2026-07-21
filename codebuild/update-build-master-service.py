#!/usr/bin/env python3

import argparse
import copy
from pathlib import Path

import boto3
import yaml

# Project inventory lives in targets/master.txt (gitignored). See master.txt.example.
DEFAULT_PROJECTS_FILE = Path(__file__).resolve().parent / "targets" / "master.txt"

# =========================
# 👉 Mend commands to append
# =========================
LINES_TO_APPEND = [
    "curl https://downloads.mend.io/cli/linux_amd64/mend -o /usr/local/bin/mend && chmod +x /usr/local/bin/mend",
    "mend image $AWS_ACCOUNT_ID.dkr.ecr.$AWS_DEFAULT_REGION.amazonaws.com/ais-use2-dev-$SERVICE_NAME-ecr:$IMAGE_TAG --local-pull -s \"BB_aistrike//BB_${SERVICE_NAME}_master\" || true",
]


def load_projects_from_file(path):
    path = Path(path)
    if not path.is_file():
        return []
    return [
        line.strip()
        for line in path.read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


# =========================
# Fetch project details
# =========================
def get_project_details(client, names):
    response = client.batch_get_projects(names=names)
    return response.get("projects", [])


# =========================
# Modify buildspec
# =========================
def append_to_build_phase(buildspec_str):
    try:
        spec = yaml.safe_load(buildspec_str)
    except Exception as e:
        return None, f"YAML parse error: {e}"

    if not spec:
        spec = {}

    # Ensure structure exists
    spec.setdefault("phases", {})
    spec["phases"].setdefault("build", {})
    spec["phases"]["build"].setdefault("commands", [])

    commands = spec["phases"]["build"]["commands"]

    # Idempotent append
    added = False
    for line in LINES_TO_APPEND:
        if line not in commands:
            commands.append(line)
            added = True

    if not added:
        return buildspec_str, "no_change"

    new_buildspec = yaml.safe_dump(spec, sort_keys=False)
    return new_buildspec, None


# =========================
# Update project
# =========================
def update_project(client, project, new_buildspec, dry_run):
    name = project["name"]

    if dry_run:
        print(f"[DRY RUN] Would update: {name}")
        return

    updated_source = copy.deepcopy(project["source"])
    updated_source["buildspec"] = new_buildspec

    client.update_project(
        name=name,
        source=updated_source
    )

    print(f"[UPDATED] {name}")


# =========================
# Process single project
# =========================
def process_project(client, project, dry_run):
    name = project["name"]
    source = project.get("source", {})
    buildspec = source.get("buildspec")

    if not buildspec:
        print(f"[SKIP] {name} - no inline buildspec")
        return

    new_buildspec, status = append_to_build_phase(buildspec)

    if status == "no_change":
        print(f"[SKIP] {name} - already contains lines")
        return

    if new_buildspec is None:
        print(f"[ERROR] {name} - {status}")
        return

    print(f"[MODIFY] {name}")
    update_project(client, project, new_buildspec, dry_run)


# =========================
# Main
# =========================
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Do not apply changes")
    parser.add_argument(
        "--file",
        default=str(DEFAULT_PROJECTS_FILE),
        help=f"Project names file (default: {DEFAULT_PROJECTS_FILE})",
    )
    args = parser.parse_args()

    client = boto3.client("codebuild")

    target_projects = load_projects_from_file(args.file)

    if not target_projects:
        print(
            f"❌ No projects found in {args.file}. "
            f"Copy targets/master.txt.example → targets/master.txt and fill it in."
        )
        return

    print(f"Using {len(target_projects)} projects from {args.file}")

    # Process in batches (AWS limit = 100)
    for i in range(0, len(target_projects), 100):
        batch = target_projects[i:i + 100]

        projects = get_project_details(client, batch)
        found_names = {p["name"] for p in projects}
        missing = set(batch) - found_names

        for m in missing:
            print(f"[WARNING] Not found: {m}")

        for project in projects:
            process_project(client, project, args.dry_run)


if __name__ == "__main__":
    main()