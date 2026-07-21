import boto3
import csv
from datetime import datetime

ecr = boto3.client("ecr")


def get_all_repositories():
    repos = []
    paginator = ecr.get_paginator("describe_repositories")
    for page in paginator.paginate():
        repos.extend(page["repositories"])
    return repos


def get_all_images(repository_name):
    images = []
    paginator = ecr.get_paginator("describe_images")
    for page in paginator.paginate(repositoryName=repository_name):
        images.extend(page["imageDetails"])
    return images


def bytes_to_mb(size_bytes):
    return round(size_bytes / (1024 * 1024), 2)


def process_repository(repo):
    repo_name = repo["repositoryName"]
    images = get_all_images(repo_name)

    if not images:
        return {
            "repository": repo_name,
            "latest_image_size_mb": 0,
            "total_repo_size_mb": 0,
            "image_count": 0
        }

    total_size = sum(img.get("imageSizeInBytes", 0) for img in images)

    latest_image = max(
        images,
        key=lambda x: x.get("imagePushedAt", datetime.min)
    )

    latest_size = latest_image.get("imageSizeInBytes", 0)

    return {
        "repository": repo_name,
        "latest_image_size_mb": bytes_to_mb(latest_size),
        "total_repo_size_mb": bytes_to_mb(total_size),
        "image_count": len(images)
    }


def write_to_csv(results, filename="ecr_report.csv"):
    fieldnames = [
        "repository",
        "latest_image_size_mb",
        "total_repo_size_mb",
        "image_count"
    ]

    with open(filename, mode="w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)


def main():
    repositories = get_all_repositories()
    results = []

    print(f"{'Repository':40} {'Latest(MB)':>12} {'Total(MB)':>12} {'Images':>8}")
    print("-" * 75)

    for repo in repositories:
        result = process_repository(repo)
        results.append(result)

        print(
            f"{result['repository']:40} "
            f"{result['latest_image_size_mb']:12} "
            f"{result['total_repo_size_mb']:12} "
            f"{result['image_count']:8}"
        )

    write_to_csv(results)
    print("\nCSV file written: ecr_report.csv")


if __name__ == "__main__":
    main()