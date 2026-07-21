# Development toolkit

AWS / EKS / CodeBuild helper scripts, organized by tool.

**Important:** Scripts and files that embed static config (project lists, VPC/account
IDs, API tokens, skip lists) are **gitignored**. Safe templates live in
[`.local.example/`](.local.example/). Copy into `.local/` (also gitignored) before use.

```bash
mkdir -p .local
cp .local.example/bitbucket.env.example .local/bitbucket.env
cp .local.example/mend-env-vars.json.example .local/mend-env-vars.json
cp .local.example/qa-infra.json.example .local/qa-infra.json
cp .local.example/iam-oidc.json.example .local/iam-oidc.json
cp .local.example/codebuild-cluster.json.example .local/codebuild-cluster.json
cp .local.example/mend.json.example .local/mend.json
cp .local.example/banyax-skip.txt.example .local/banyax-skip.txt
# then edit files under .local/ with real values
```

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
| `.local/` | **Your** static config / secrets (gitignored) |
| `.local.example/` | Safe empty templates (committed) |
| `lib/` | Shared helpers (e.g. load `.local/` config) |
| `mend-scope-compare/` | Generated compare JSON (gitignored) |

## CodeBuild target lists

- `codebuild/targets/master.txt` — `update-build-master-service.py`
- `codebuild/targets/main.txt` — `update-build-main-services.py`
- `qa/deployments.txt` — QA create/update scripts

All of the above are gitignored. Start from `*.example` files.

## Mend scope update

From `mend/`:

```bash
cd mend
PYTHONNOUSERSITE=1 python3 compare-mend-scope-dry-run.py --scan
PYTHONNOUSERSITE=1 python3 update-mend-scope-by-branch.py --dry-run
PYTHONNOUSERSITE=1 python3 update-mend-scope-by-branch.py
```

## Secrets export

```bash
cd secrets
python3 get-secrets.py
```

Do not commit decoded dumps.

## Rotate leaked credentials

Bitbucket app passwords and a Mend user key were previously hardcoded in scripts.
If this tree was ever pushed or shared, rotate those credentials and keep
replacements only under `.local/`.
