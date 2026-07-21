from kubernetes import client, config
import sys

namespace = sys.argv[1] if len(sys.argv) > 1 else "default"

def main():
    try:
        # Load kubeconfig (works for EKS if configured)
        config.load_kube_config()
    except Exception as e:
        print(f"Failed to load kubeconfig: {e}")
        return

    v1_apps = client.AppsV1Api()

    try:
        deployments = v1_apps.list_namespaced_deployment(namespace=namespace)
    except Exception as e:
        print(f"Error fetching deployments: {e}")
        return

    print(f"Deployments in namespace '{namespace}':")
    for dep in deployments.items:
        print(dep.metadata.name)

if __name__ == "__main__":
    main()