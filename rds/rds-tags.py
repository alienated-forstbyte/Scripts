#!/usr/bin/env python3
"""
===============================================================================
AWS Resource Tag Inventory Script
===============================================================================

Description:
    Scans AWS regions for RDS, ElastiCache, OpenSearch, MSK, DynamoDB,
    and RedShift resources, and exports their tags to JSON and CSV.

Usage:
    python rds-tags.py
    python rds-tags.py --dry-run
    python rds-tags.py --regions us-east-1,eu-west-1 --output my_inventory

Output:
    <prefix>.json
    <prefix>.csv
"""

import argparse
import boto3
import csv
import json
import sys
from botocore.exceptions import ClientError, NoCredentialsError


SERVICES = [
    "RDS",
    "ElastiCache",
    "OpenSearch",
    "MSK",
    "DynamoDB",
    "RedShift",
]


def get_tags_for_arn(client, service, arn):
    try:
        if service in ("RDS", "ElastiCache"):
            response = client.list_tags_for_resource(ResourceName=arn)
            return {t["Key"]: t["Value"] for t in response.get("TagList", [])}
        elif service == "OpenSearch":
            response = client.list_tags(ARN=arn)
            return {t["Key"]: t["Value"] for t in response.get("TagList", [])}
        elif service == "MSK":
            response = client.list_tags_for_resource(ResourceArn=arn)
            return response.get("Tags", {})
        elif service == "DynamoDB":
            response = client.list_tags_of_resource(ResourceArn=arn)
            return {t["Key"]: t["Value"] for t in response.get("Tags", [])}
        elif service == "RedShift":
            response = client.describe_tags(ResourceName=arn)
            return {
                t["Tag"]["Key"]: t["Tag"]["Value"]
                for t in response.get("TaggedResources", [])
            }
    except ClientError as e:
        print(f"  Could not retrieve tags: {e}")
    return {}


def scan_rds(session, region):
    client = session.client("rds", region_name=region)
    paginator = client.get_paginator("describe_db_instances")
    results = []

    for page in paginator.paginate():
        for db in page["DBInstances"]:
            arn = db["DBInstanceArn"]
            tags = get_tags_for_arn(client, "RDS", arn)
            results.append({
                "Service": "RDS",
                "Region": region,
                "ResourceId": db["DBInstanceIdentifier"],
                "ARN": arn,
                "Engine": db.get("Engine", ""),
                "EngineVersion": db.get("EngineVersion", ""),
                "Status": db.get("DBInstanceStatus", ""),
                "InstanceClass": db.get("DBInstanceClass", ""),
                "MultiAZ": db.get("MultiAZ", ""),
                "StorageGB": db.get("AllocatedStorage", ""),
                "Endpoint": (
                    db["Endpoint"]["Address"] if "Endpoint" in db else ""
                ),
                "Tags": tags,
            })
            print(f"  [RDS] {db['DBInstanceIdentifier']} ({len(tags)} tags)")

    return results


def scan_elasticache(session, region):
    client = session.client("elasticache", region_name=region)
    paginator = client.get_paginator("describe_cache_clusters")
    results = []

    for page in paginator.paginate():
        for cluster in page["CacheClusters"]:
            arn = cluster.get("ARN", "")
            if not arn:
                continue
            tags = get_tags_for_arn(client, "ElastiCache", arn)
            results.append({
                "Service": "ElastiCache",
                "Region": region,
                "ResourceId": cluster["CacheClusterId"],
                "ARN": arn,
                "Engine": cluster.get("Engine", ""),
                "EngineVersion": cluster.get("EngineVersion", ""),
                "Status": cluster.get("CacheClusterStatus", ""),
                "CacheNodeType": cluster.get("CacheNodeType", ""),
                "NumCacheNodes": cluster.get("NumCacheNodes", 0),
                "Tags": tags,
            })
            print(f"  [ElastiCache] {cluster['CacheClusterId']} ({len(tags)} tags)")

    return results


def scan_opensearch(session, region):
    client = session.client("opensearch", region_name=region)
    results = []

    try:
        domains = client.list_domain_names()
        domain_names = [d["DomainName"] for d in domains.get("DomainNames", [])]
        if not domain_names:
            return results

        for i in range(0, len(domain_names), 5):
            batch = domain_names[i:i + 5]
            response = client.describe_domains(DomainNames=batch)
            for domain in response.get("DomainStatusList", []):
                arn = domain.get("ARN", "")
                if not arn:
                    continue
                tags = get_tags_for_arn(client, "OpenSearch", arn)
                config = domain.get("ClusterConfig", {})
                results.append({
                    "Service": "OpenSearch",
                    "Region": region,
                    "ResourceId": domain["DomainName"],
                    "ARN": arn,
                    "EngineVersion": domain.get("EngineVersion", ""),
                    "Status": (
                        "Active"
                        if not domain.get("Processing", False)
                        else "Processing"
                    ),
                    "InstanceType": config.get("InstanceType", ""),
                    "InstanceCount": config.get("InstanceCount", 0),
                    "Tags": tags,
                })
                print(f"  [OpenSearch] {domain['DomainName']} ({len(tags)} tags)")
    except ClientError as e:
        print(f"  OpenSearch scan error: {e}")

    return results


def scan_msk(session, region):
    client = session.client("kafka", region_name=region)
    paginator = client.get_paginator("list_clusters")
    results = []

    try:
        for page in paginator.paginate():
            for cluster in page.get("ClusterInfoList", []):
                arn = cluster.get("ClusterArn", "")
                if not arn:
                    continue
                tags = get_tags_for_arn(client, "MSK", arn)
                broker_info = cluster.get("BrokerNodeGroupInfo", {})
                results.append({
                    "Service": "MSK",
                    "Region": region,
                    "ResourceId": cluster.get("ClusterName", ""),
                    "ARN": arn,
                    "KafkaVersion": (
                        cluster.get("CurrentBrokerSoftwareInfo", {})
                        .get("KafkaVersion", "")
                    ),
                    "Status": cluster.get("State", ""),
                    "BrokerNodeType": broker_info.get("InstanceType", ""),
                    "NumberOfBrokerNodes": cluster.get("NumberOfBrokerNodes", 0),
                    "Tags": tags,
                })
                print(
                    f"  [MSK] {cluster.get('ClusterName', '')} "
                    f"({len(tags)} tags)"
                )
    except ClientError as e:
        print(f"  MSK scan error: {e}")

    return results


def scan_dynamodb(session, region):
    client = session.client("dynamodb", region_name=region)
    paginator = client.get_paginator("list_tables")
    results = []

    try:
        for page in paginator.paginate():
            for table_name in page.get("TableNames", []):
                desc = client.describe_table(TableName=table_name)
                table = desc.get("Table", {})
                arn = table.get("TableArn", "")
                if not arn:
                    continue
                tags = get_tags_for_arn(client, "DynamoDB", arn)
                results.append({
                    "Service": "DynamoDB",
                    "Region": region,
                    "ResourceId": table_name,
                    "ARN": arn,
                    "Status": table.get("TableStatus", ""),
                    "ItemCount": table.get("ItemCount", 0),
                    "TableSizeBytes": table.get("TableSizeBytes", 0),
                    "BillingMode": (
                        table.get("BillingModeSummary", {}).get("BillingMode", "")
                        if "BillingModeSummary" in table
                        else ""
                    ),
                    "Tags": tags,
                })
                print(f"  [DynamoDB] {table_name} ({len(tags)} tags)")
    except ClientError as e:
        print(f"  DynamoDB scan error: {e}")

    return results


def scan_redshift(session, region):
    client = session.client("redshift", region_name=region)
    paginator = client.get_paginator("describe_clusters")
    results = []

    try:
        for page in paginator.paginate():
            for cluster in page.get("Clusters", []):
                arn = cluster.get("ClusterNamespaceArn", "")
                if not arn:
                    continue
                tags = get_tags_for_arn(client, "RedShift", arn)
                results.append({
                    "Service": "RedShift",
                    "Region": region,
                    "ResourceId": cluster["ClusterIdentifier"],
                    "ARN": arn,
                    "Engine": "Redshift",
                    "EngineVersion": cluster.get("ClusterVersion", ""),
                    "Status": cluster.get("ClusterStatus", ""),
                    "NodeType": cluster.get("NodeType", ""),
                    "NumberOfNodes": cluster.get("NumberOfNodes", 0),
                    "Tags": tags,
                })
                print(
                    f"  [RedShift] {cluster['ClusterIdentifier']} "
                    f"({len(tags)} tags)"
                )
    except ClientError as e:
        print(f"  RedShift scan error: {e}")

    return results


SERVICE_SCANNERS = [
    ("RDS", scan_rds),
    ("ElastiCache", scan_elasticache),
    ("OpenSearch", scan_opensearch),
    ("MSK", scan_msk),
    ("DynamoDB", scan_dynamodb),
    ("RedShift", scan_redshift),
]


def main():
    parser = argparse.ArgumentParser(
        description="Export AWS resource tags across all regions."
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be scanned without generating files.",
    )

    parser.add_argument(
        "--regions",
        help="Comma-separated list of regions (e.g. us-east-1,eu-west-1). "
             "If omitted, all opted-in regions are scanned.",
    )

    parser.add_argument(
        "--output",
        default="rds_inventory",
        help="Output file prefix (default: rds_inventory)",
    )

    parser.add_argument(
        "--services",
        help="Comma-separated list of services to scan: "
             f"{', '.join(SERVICES)}. If omitted, all are scanned.",
    )

    args = parser.parse_args()

    if args.services:
        selected_services = [s.strip() for s in args.services.split(",")]
        invalid = [s for s in selected_services if s not in SERVICES]
        if invalid:
            print(f"Unknown services: {', '.join(invalid)}")
            print(f"Valid services: {', '.join(SERVICES)}")
            sys.exit(1)
        scanners = [(n, s) for n, s in SERVICE_SCANNERS if n in selected_services]
    else:
        scanners = SERVICE_SCANNERS

    try:
        session = boto3.Session()
        ec2 = session.client("ec2", region_name=session.region_name or "us-east-1")
    except NoCredentialsError:
        print("AWS credentials not found.")
        sys.exit(1)

    if args.regions:
        regions = sorted(r.strip() for r in args.regions.split(","))
    else:
        try:
            regions = sorted(
                region["RegionName"]
                for region in ec2.describe_regions(AllRegions=False)["Regions"]
            )
        except ClientError as e:
            print(f"Unable to retrieve regions: {e}")
            sys.exit(1)

    print(f"\nFound {len(regions)} AWS regions.\n")

    if args.dry_run:
        print("DRY RUN ENABLED\n")

    results = []

    for region in regions:
        print("=" * 70)
        print(f"Scanning Region: {region}")
        print("=" * 70)

        if args.dry_run:
            print(f"Would scan: {', '.join(s for s, _ in scanners)}\n")
            continue

        for service_name, scanner in scanners:
            print(f"\n  --- {service_name} ---")
            try:
                region_results = scanner(session, region)
                results.extend(region_results)
            except ClientError as e:
                print(f"  Unable to scan {service_name} in {region}: {e}")

    if args.dry_run:
        print("\nDry run completed.")
        sys.exit(0)

    # -------------------------------------------------------------------------
    # JSON Export
    # -------------------------------------------------------------------------

    json_file = f"{args.output}.json"

    with open(json_file, "w") as f:
        json.dump(results, f, indent=4)

    print(f"\nJSON written to {json_file}")

    # -------------------------------------------------------------------------
    # Build Dynamic CSV Columns
    # -------------------------------------------------------------------------

    all_tag_keys = set()
    for item in results:
        all_tag_keys.update(item.get("Tags", {}).keys())

    csv_columns = []
    for item in results:
        for key in item:
            if key != "Tags" and key not in csv_columns:
                csv_columns.append(key)

    priority_cols = ["Service", "Region", "ResourceId", "ARN", "Status"]
    ordered = [c for c in priority_cols if c in csv_columns]
    ordered.extend(sorted(c for c in csv_columns if c not in priority_cols))
    ordered.extend(sorted(all_tag_keys))

    # -------------------------------------------------------------------------
    # CSV Export
    # -------------------------------------------------------------------------

    csv_file = f"{args.output}.csv"

    with open(csv_file, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=ordered, extrasaction="ignore")
        writer.writeheader()

        for item in results:
            row = {k: v for k, v in item.items() if k != "Tags"}
            row.update(item.get("Tags", {}))
            writer.writerow(row)

    print(f"CSV written to {csv_file}")

    # -------------------------------------------------------------------------
    # Summary
    # -------------------------------------------------------------------------

    print("\n" + "=" * 70)
    print("Inventory Complete")
    print("=" * 70)
    print(f"Regions Scanned : {len(regions)}")
    print(f"Resources Found : {len(results)}")
    print(f"JSON File       : {json_file}")
    print(f"CSV File        : {csv_file}")
    print("=" * 70)


if __name__ == "__main__":
    main()
