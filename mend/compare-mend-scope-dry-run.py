#!/usr/bin/env python3
"""
Fetch live CodeBuild project JSON, dry-run the Mend scope patch in memory,
write before/after JSON, and compare what would change.

Uses the same patch logic as update-mend-scope-by-branch.py — does NOT call
update_project. Safe to run anytime.

Usage (from Development/mend/):
  # One project
  PYTHONNOUSERSITE=1 python3 compare-mend-scope-dry-run.py \\
      --project ais-use2-dev-iam-service

  # All matching projects that contain mend_26_06
  PYTHONNOUSERSITE=1 python3 compare-mend-scope-dry-run.py --scan

  # Custom output dir
  PYTHONNOUSERSITE=1 python3 compare-mend-scope-dry-run.py \\
      --project ais-use2-dev-ui --out-dir ./mend-diff
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import boto3


def _load_mend_module():
    """Load sibling hyphenated script."""
    path = Path(__file__).resolve().parent / "update-mend-scope-by-branch.py"
    spec = importlib.util.spec_from_file_location("mend_scope_update", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


mend = _load_mend_module()


def json_safe(obj: Any) -> Any:
    """Make boto3 response JSON-serializable."""
    if isinstance(obj, dict):
        return {k: json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [json_safe(v) for v in obj]
    if isinstance(obj, (dt.datetime, dt.date)):
        return obj.isoformat()
    if isinstance(obj, bytes):
        return obj.decode("utf-8", errors="replace")
    return obj


def deep_diff(before: Any, after: Any, path: str = "") -> list[dict]:
    """Return list of {path, before, after} for every leaf difference."""
    diffs: list[dict] = []

    if type(before) is not type(after) and not (
        isinstance(before, (int, float)) and isinstance(after, (int, float))
    ):
        diffs.append({"path": path or "$", "before": before, "after": after})
        return diffs

    if isinstance(before, dict):
        keys = set(before) | set(after)
        for key in sorted(keys):
            child = f"{path}.{key}" if path else key
            if key not in before:
                diffs.append({"path": child, "before": None, "after": after[key]})
            elif key not in after:
                diffs.append({"path": child, "before": before[key], "after": None})
            else:
                diffs.extend(deep_diff(before[key], after[key], child))
        return diffs

    if isinstance(before, list):
        if before != after:
            if len(before) == len(after):
                for i, (b, a) in enumerate(zip(before, after)):
                    diffs.extend(deep_diff(b, a, f"{path}[{i}]"))
            else:
                diffs.append({"path": path or "$", "before": before, "after": after})
        return diffs

    if before != after:
        diffs.append({"path": path or "$", "before": before, "after": after})
    return diffs


def project_snapshot(project: dict) -> dict:
    return json_safe(copy.deepcopy(project))


def dry_run_after_project(project: dict) -> tuple[dict | None, dict]:
    """
    Build after-state project JSON as if update ran, without calling AWS write.
    Returns (after_project_or_None, meta).
    """
    meta: dict[str, Any] = {
        "name": project.get("name"),
        "eligible": False,
        "reason": None,
        "branch": None,
        "replacements": 0,
        "update_payload": None,
    }

    source = project.get("source") or {}
    buildspec = source.get("buildspec")

    if not buildspec:
        meta["reason"] = "no_inline_buildspec"
        return None, meta

    if mend.OLD_SCOPE not in buildspec:
        meta["reason"] = "no_mend_26_06"
        return None, meta

    branch = mend.resolve_branch(project)
    if branch not in ("main", "master"):
        meta["reason"] = (
            f"sourceVersion_not_main_or_master:{project.get('sourceVersion')!r}"
        )
        return None, meta

    new_buildspec, count = mend.patch_buildspec_text(buildspec, branch)
    if not new_buildspec or count == 0:
        meta["reason"] = "no_change"
        return None, meta

    meta["eligible"] = True
    meta["branch"] = branch
    meta["replacements"] = count
    meta["update_payload"] = mend.source_payload_for_buildspec_only(
        project, new_buildspec
    )

    after = copy.deepcopy(project)
    after["source"] = copy.deepcopy(after.get("source") or {})
    after["source"]["buildspec"] = new_buildspec
    return json_safe(after), meta


def summarize_diff(diffs: list[dict]) -> dict:
    expected = []
    unexpected = []
    for d in diffs:
        path = d["path"]
        if path == "source.buildspec" or path.startswith("source.buildspec"):
            expected.append(d)
        else:
            unexpected.append(d)
    return {
        "total_diffs": len(diffs),
        "expected_buildspec_only": len(unexpected) == 0 and len(expected) > 0,
        "expected": expected,
        "unexpected": unexpected,
    }


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def _scope_snippet(buildspec: str) -> str:
    for line in buildspec.splitlines():
        if "BB_aistrike//BB_" in line or "mend image" in line:
            return line.strip()[:240]
    return buildspec[:240]


def process_one(project: dict, out_dir: Path) -> dict:
    name = project["name"]
    before = project_snapshot(project)
    after, meta = dry_run_after_project(project)

    project_dir = out_dir / name
    write_json(project_dir / "before.json", before)

    result: dict[str, Any] = {
        "name": name,
        "meta": meta,
        "compare": None,
    }

    if after is None:
        write_json(project_dir / "meta.json", meta)
        print(f"[SKIP] {name} - {meta['reason']}")
        return result

    write_json(project_dir / "after.json", after)
    write_json(project_dir / "update_payload.json", meta["update_payload"])

    diffs = deep_diff(before, after)
    summary = summarize_diff(diffs)

    compact_diffs = []
    for d in diffs:
        entry: dict[str, Any] = {"path": d["path"]}
        b, a = d.get("before"), d.get("after")
        if d["path"] == "source.buildspec" and isinstance(b, str) and isinstance(a, str):
            entry["before_snippet"] = _scope_snippet(b)
            entry["after_snippet"] = _scope_snippet(a)
            entry["before_len"] = len(b)
            entry["after_len"] = len(a)
        else:
            entry["before"] = b
            entry["after"] = a
        compact_diffs.append(entry)

    compare = {
        "total_diffs": summary["total_diffs"],
        "expected_buildspec_only": summary["expected_buildspec_only"],
        "unexpected_count": len(summary["unexpected"]),
        "diffs": compact_diffs,
    }
    write_json(project_dir / "diff.json", compare)
    write_json(project_dir / "meta.json", meta)

    result["compare"] = compare

    ok = summary["expected_buildspec_only"]
    tag = "OK" if ok else "UNEXPECTED"
    print(
        f"[{tag}] {name}  branch={meta['branch']}  "
        f"replacements={meta['replacements']}  "
        f"diffs={len(diffs)}  unexpected={len(summary['unexpected'])}"
    )
    if not ok:
        for u in summary["unexpected"]:
            print(f"       !! {u['path']}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Dump CodeBuild project JSON before vs dry-run-after Mend scope patch, "
            "and compare. Never writes to AWS."
        )
    )
    parser.add_argument(
        "--project",
        action="append",
        dest="projects",
        help="CodeBuild project name (repeatable)",
    )
    parser.add_argument(
        "--scan",
        action="store_true",
        help=(
            f"Scan {mend.PREFIX}* (skip *{mend.SKIP_WORD}*) "
            "and only process projects containing mend_26_06"
        ),
    )
    parser.add_argument("--region", default=mend.DEFAULT_REGION)
    default_out = Path(__file__).resolve().parent.parent / "mend-scope-compare"
    parser.add_argument(
        "--out-dir",
        default=str(default_out),
        help=f"Directory for before/after/diff JSON (default: {default_out})",
    )
    parser.add_argument(
        "--summary-json",
        default=None,
        help="Optional path for overall summary JSON",
    )
    args = parser.parse_args()

    if not args.projects and not args.scan:
        parser.error("Provide --project NAME and/or --scan")

    client = boto3.client("codebuild", region_name=args.region)
    out_dir = Path(args.out_dir)

    names: list[str] = []
    if args.projects:
        names.extend(args.projects)

    if args.scan:
        all_names = mend.get_all_projects(client)
        names.extend(
            p
            for p in all_names
            if p.startswith(mend.PREFIX) and mend.SKIP_WORD not in p
        )

    seen: set[str] = set()
    unique_names: list[str] = []
    for n in names:
        if n not in seen:
            seen.add(n)
            unique_names.append(n)

    print(f"Comparing {len(unique_names)} project(s) in {args.region}")
    print(f"Output dir: {out_dir.resolve()}\n")

    results = []
    unexpected_count = 0
    eligible = 0

    for i in range(0, len(unique_names), 100):
        batch = unique_names[i : i + 100]
        projects = mend.get_project_details(client, batch)
        found = {p["name"] for p in projects}
        for missing in sorted(set(batch) - found):
            print(f"[MISSING] {missing}")
            results.append(
                {"name": missing, "meta": {"reason": "not_found"}, "compare": None}
            )

        for project in projects:
            if args.scan and not args.projects:
                buildspec = (project.get("source") or {}).get("buildspec") or ""
                if mend.OLD_SCOPE not in buildspec:
                    continue
            r = process_one(project, out_dir)
            results.append(r)
            if r.get("meta", {}).get("eligible"):
                eligible += 1
            cmp_ = r.get("compare") or {}
            unexpected_count += int(cmp_.get("unexpected_count") or 0)

    summary = {
        "region": args.region,
        "projects_considered": len(unique_names),
        "eligible_for_patch": eligible,
        "unexpected_field_diffs": unexpected_count,
        "out_dir": str(out_dir.resolve()),
        "results": results,
    }
    summary_path = (
        Path(args.summary_json) if args.summary_json else out_dir / "summary.json"
    )
    write_json(summary_path, summary)

    print("\n--- Summary ---")
    print(f"  eligible_for_patch:      {eligible}")
    print(f"  unexpected_field_diffs:  {unexpected_count}")
    print(f"  wrote:                   {summary_path}")

    return 1 if unexpected_count else 0


if __name__ == "__main__":
    sys.exit(main())
