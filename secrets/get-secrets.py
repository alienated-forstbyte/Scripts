import json
import base64
import subprocess
from pathlib import Path
import yaml

# Dump next to this script (Development/secrets/), not a nested secrets/secrets/
OUTPUT_DIR = Path(__file__).resolve().parent

def kubectl(cmd: str) -> str:
    return subprocess.check_output(cmd, shell=True, text=True)

def decode(val: str) -> str:
    return base64.b64decode(val).decode("utf-8", errors="replace")

def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    raw = kubectl("kubectl get secrets --all-namespaces -o json")
    secrets = json.loads(raw)["items"]

    for s in secrets:
        namespace = s["metadata"]["namespace"]
        name = s["metadata"]["name"]
        secret_type = s.get("type", "")
        annotations = s["metadata"].get("annotations", {}) or {}

        ns_dir = OUTPUT_DIR / namespace
        ns_dir.mkdir(exist_ok=True)

        outfile = ns_dir / f"{name}.yaml"

        data = {}
        for k, v in (s.get("data") or {}).items():
            data[k] = decode(v)

        manifest = {
            "apiVersion": "v1",
            "kind": "Secret",
            "metadata": {
                "name": name,
                "namespace": namespace,
                "annotations": annotations
            },
            "type": secret_type,
            "data": data
        }

        with outfile.open("w") as f:
            yaml.safe_dump(
                manifest,
                f,
                default_flow_style=False,
                sort_keys=False
            )

    print(f"[+] Secrets exported to {OUTPUT_DIR}/")

if __name__ == "__main__":
    main()
