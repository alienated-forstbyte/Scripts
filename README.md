# Development toolkit

AWS / EKS / CodeBuild helper scripts, organized by tool.

## Layout

| Folder | Purpose |
|--------|---------|
| `codebuild/` | Trigger, update, and inspect CodeBuild projects / buildspecs |
| `ecr/` | ECR size reports and related helpers |
| `mend/` | Mend product-scope updates and dry-run compare |
| `secrets/` | Export K8s secrets (decoded dumps stay here; gitignored) |
| `iam/` | IAM / OIDC helpers |
| `karpenter/` | Karpenter nodepool helpers |
| `bitbucket/` | Bitbucket activity / repo reports |
| `rds/` | RDS inventory and tagging |
| `qa/` | QA-environment CodeBuild / ECR scripts |
| `archive/` | Duplicate / one-off scripts kept for reference |
| `mend-scope-compare/` | Generated compare JSON (gitignored) |

## CodeBuild target lists

Service inventories are **not** committed. They live in gitignored files:

- `codebuild/targets/master.txt` — `update-build-master-service.py`
- `codebuild/targets/main.txt` — `update-build-main-services.py`
- `qa/deployments.txt` — QA create/update scripts

```bash
cd codebuild/targets
cp master.txt.example master.txt   # edit
cp main.txt.example main.txt

cd ../
PYTHONNOUSERSITE=1 python3 update-build-master-service.py --dry-run
PYTHONNOUSERSITE=1 python3 update-build-main-services.py --dry-run
```

## Mend scope update

From `mend/`:

```bash
cd mend
PYTHONNOUSERSITE=1 python3 compare-mend-scope-dry-run.py --scan
PYTHONNOUSERSITE=1 python3 update-mend-scope-by-branch.py --dry-run
PYTHONNOUSERSITE=1 python3 update-mend-scope-by-branch.py
```

Compare output defaults to `../mend-scope-compare/`.

## Secrets export

```bash
cd secrets
python3 get-secrets.py
```

Writes namespace folders next to the script. Do not commit decoded dumps.
