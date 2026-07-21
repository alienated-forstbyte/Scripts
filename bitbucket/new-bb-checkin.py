import csv
import subprocess

from pathlib import Path
from datetime import datetime, timedelta

# =========================================================
# CONFIG
# =========================================================

WORKSPACE = "aistrike"

# repos.txt should contain:
# repo1
# repo2
# repo3
REPO_FILE = "repos.txt"

# Days to analyze
DAYS = 7

# Clone directory
CLONE_DIR = "bitbucket_repos"

# Output directory
OUTPUT_DIR = "repo_csvs"

# Ignore branches
EXCLUDED_BRANCHES = {
    "main",
    "master",
    "develop",
    "development"
}

# =========================================================
# GLOBALS
# =========================================================

cutoff_date = (
    datetime.now() - timedelta(days=DAYS)
).strftime("%Y-%m-%d")

# =========================================================
# HELPERS
# =========================================================

def run_command(cmd, cwd=None):

    result = subprocess.run(
        cmd,
        cwd=cwd,
        shell=True,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        raise Exception(result.stderr)

    return result.stdout.strip()

# =========================================================
# LOAD REPOS
# =========================================================

def load_repositories():

    with open(REPO_FILE) as f:

        repos = [
            line.strip()
            for line in f.readlines()
            if line.strip()
        ]

    return repos

# =========================================================
# CLONE / FETCH
# =========================================================

def prepare_repo(repo_name):

    repo_url = (
        f"https://bitbucket.org/"
        f"{WORKSPACE}/{repo_name}.git"
    )

    repo_path = Path(CLONE_DIR) / repo_name

    repo_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    if not repo_path.exists():

        print(f"\nCLONING {repo_name}")

        run_command(
            f"git clone --mirror {repo_url} {repo_path}"
        )

    else:

        print(f"\nFETCHING {repo_name}")

        run_command(
            "git fetch --all --prune",
            cwd=repo_path
        )

    return repo_path

# =========================================================
# ANALYZE REPO
# =========================================================

def analyze_repo(repo_name, repo_path):

    rows = []

    branches_output = run_command(
        "git for-each-ref "
        "--format='%(refname:short)' "
        "refs/heads",
        cwd=repo_path
    )

    branches = branches_output.splitlines()

    print(f"FOUND {len(branches)} BRANCHES")

    for branch in branches:

        branch_name = branch.strip()

        if not branch_name:
            continue

        if branch_name in EXCLUDED_BRANCHES:
            continue

        print(f"  CHECKING {branch_name}")

        try:

            commit_cmd = (
                f'git log "{branch_name}" '
                f'--since="{cutoff_date}" '
                f'--pretty=oneline'
            )

            commits_output = run_command(
                commit_cmd,
                cwd=repo_path
            )

            commit_count = 0

            if commits_output:

                commit_count = len(
                    commits_output.splitlines()
                )

            if commit_count == 0:
                continue

            rows.append({
                "repo": repo_name,
                "branch": branch_name,
                "commits_7d": commit_count
            })

        except Exception as e:

            print(
                f"FAILED BRANCH {branch_name}"
            )

            print(str(e))

    return rows

# =========================================================
# EXPORT CSV
# =========================================================

def export_csv(repo_name, rows):

    Path(OUTPUT_DIR).mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        Path(OUTPUT_DIR)
        / f"{repo_name}_activity.csv"
    )

    rows = sorted(
        rows,
        key=lambda x: x["commits_7d"],
        reverse=True
    )

    with open(
        output_file,
        "w",
        newline="",
        encoding="utf-8"
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=[
                "repo",
                "branch",
                "commits_7d"
            ]
        )

        writer.writeheader()

        writer.writerows(rows)

    print(f"CSV CREATED -> {output_file}")

# =========================================================
# MAIN
# =========================================================

def main():

    repos = load_repositories()

    print(f"FOUND {len(repos)} REPOSITORIES")

    for repo_name in repos:

        try:

            repo_path = prepare_repo(repo_name)

            rows = analyze_repo(
                repo_name,
                repo_path
            )

            export_csv(
                repo_name,
                rows
            )

        except Exception as e:

            print(f"\nFAILED REPO {repo_name}")
            print(str(e))

# =========================================================
# ENTRYPOINT
# =========================================================

if __name__ == "__main__":

    main()