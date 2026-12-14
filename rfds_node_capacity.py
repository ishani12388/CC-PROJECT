from kubernetes import client, config
from kubernetes.client.rest import ApiException


class NodeCapacityChecker:
    def __init__(self):
        try:
            config.load_kube_config()
        except Exception:
            config.load_incluster_config()

        self.core = client.CoreV1Api()

    @staticmethod
    def cpu_millicores(value):
        value = str(value)
        if value.endswith("m"):
            return float(value[:-1])
        return float(value) * 1000

    @staticmethod
    def memory_mib(value):
        value = str(value)
        units = {
            "Ki": 1 / 1024,
            "Mi": 1,
            "Gi": 1024,
            "Ti": 1024 * 1024,
            "K": 1 / 1000,
            "M": 1,
            "G": 1000,
        }
        for suffix, factor in units.items():
            if value.endswith(suffix):
                return float(value[:-len(suffix)]) * factor
        return float(value) / (1024 * 1024)

    def node_snapshot(self):
        nodes = self.core.list_node().items
        pods = self.core.list_pod_for_all_namespaces().items
        snapshot = []

        for node in nodes:
            if not any(
                condition.type == "Ready" and condition.status == "True"
                for condition in (node.status.conditions or [])
            ):
                continue

            alloc = node.status.allocatable
            cpu_total = self.cpu_millicores(alloc["cpu"])
            mem_total = self.memory_mib(alloc["memory"])

            cpu_used = 0.0
            mem_used = 0.0

            for pod in pods:
                if pod.spec.node_name != node.metadata.name:
                    continue
                if pod.status.phase in ("Succeeded", "Failed"):
                    continue

                for container in pod.spec.containers or []:
                    requests = (container.resources.requests or {}) if container.resources else {}
                    cpu_used += self.cpu_millicores(requests.get("cpu", "0"))
                    mem_used += self.memory_mib(requests.get("memory", "0"))

                # Include init-container requests conservatively.
                for container in pod.spec.init_containers or []:
                    requests = (container.resources.requests or {}) if container.resources else {}
                    cpu_used = max(
                        cpu_used,
                        self.cpu_millicores(requests.get("cpu", "0"))
                    )
                    mem_used = max(
                        mem_used,
                        self.memory_mib(requests.get("memory", "0"))
                    )

            snapshot.append({
                "node": node.metadata.name,
                "cpu_free": max(0, cpu_total - cpu_used),
                "mem_free": max(0, mem_total - mem_used),
            })

        return snapshot

    def can_fit(self, cpu_m, memory_mib):
        snapshot = self.node_snapshot()

        for node in snapshot:
            if (node["cpu_free"] >= cpu_m
                    and node["mem_free"] >= memory_mib):
                return True, node["node"], snapshot

        return False, None, snapshot


if __name__ == "__main__":
    checker = NodeCapacityChecker()
    for node in checker.node_snapshot():
        print(
            f'{node["node"]}: '
            f'free CPU={node["cpu_free"]:.0f}m, '
            f'free memory={node["mem_free"]:.0f}Mi'
        )
