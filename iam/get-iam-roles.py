import boto3
import urllib.parse
import json
import copy

iam = boto3.client("iam")

OLD_ID = "9333E6EFA86709EB006CC8C58499979E"
NEW_ID = "0A8A73275782D932CF9852CA7FCC26CB"

OLD_PROVIDER = (
    "arn:aws:iam::528757812501:oidc-provider/"
    f"oidc.eks.us-east-2.amazonaws.com/id/{OLD_ID}"
)

NEW_PROVIDER = (
    "arn:aws:iam::528757812501:oidc-provider/"
    f"oidc.eks.us-east-2.amazonaws.com/id/{NEW_ID}"
)

DRY_RUN = False  # ← set to False to APPLY changes


def normalize_policy(policy):
    if isinstance(policy, str):
        policy = urllib.parse.unquote(policy)
        return json.loads(policy)
    return policy


def update_policy(policy):
    """Replace old OIDC provider everywhere in the policy"""
    policy_str = json.dumps(policy)
    if OLD_ID not in policy_str:
        return None  # no change needed

    updated_str = policy_str.replace(OLD_ID, NEW_ID)
    return json.loads(updated_str)


def find_and_update_roles():
    paginator = iam.get_paginator("list_roles")

    for page in paginator.paginate():
        for role in page["Roles"]:
            role_name = role["RoleName"]
            original_policy = normalize_policy(role["AssumeRolePolicyDocument"])

            updated_policy = update_policy(original_policy)
            if not updated_policy:
                continue

            print(f"\nRole: {role_name}")
            print("  - OIDC provider will be updated")

            if DRY_RUN:
                print("  - DRY RUN (no changes applied)")
            else:
                iam.update_assume_role_policy(
                    RoleName=role_name,
                    PolicyDocument=json.dumps(updated_policy)
                )
                print("  - UPDATED")


if __name__ == "__main__":
    print("Starting IAM trust policy update")
    print(f"Dry run: {DRY_RUN}")
    find_and_update_roles()
