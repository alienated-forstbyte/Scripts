#!/usr/bin/env python3

import json
import subprocess
from collections import defaultdict

# Mapping of memory values (MiB) to human-readable sizes
MEMORY_MAP = {
    "4096": "4GB",
    "8192": "8GB",
    "16384": "16GB",
    "32768": "32GB",
    "65536": "64GB",
    "131072": "128GB",
    "262144": "256GB",
}


def kubectl(*args):
    return subprocess.check_output(["kubectl", *args], text=True)


nodepools = json.loads(kubectl("get", "nodepool", "-o", "json"))

print("| Pool | Purpose | Instance categories | Capacity Type | Memory |Consolidation |")
print("|------|---------|-------------------|---------------|--------|-------------|")

for item in nodepools["items"]:
    name = item["metadata"]["name"]

    purpose = (
        item.get("metadata", {})
        .get("annotations", {})
        .get("docs/purpose", "-")
    )
    consolidation = (
        item.get("spec", {})
            .get("disruption", {})
            .get("consolidationPolicy", "-")
    )
    categories = set()
    capacity = set()
    memory = set()

    requirements = (
        item.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("requirements", [])
    )

    for req in requirements:
        key = req.get("key")
        values = req.get("values", [])

        if key == "karpenter.k8s.aws/instance-category":
            categories.update(values)

        elif key == "karpenter.sh/capacity-type":
            capacity.update(values)

        elif key == "karpenter.k8s.aws/instance-memory":
            for value in values:
                memory.add(MEMORY_MAP.get(value, value + "Mi"))

    categories = ", ".join(sorted(categories)) if categories else "-"
    capacity = ", ".join(sorted(capacity)) if capacity else "-"
    memory = ", ".join(sorted(memory)) if memory else "-"

    print(
        f"| `{name}` | {purpose} | {categories} | {capacity} | {memory} | {consolidation} |"
    )