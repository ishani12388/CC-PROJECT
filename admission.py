from dataclasses import dataclass


@dataclass
class AdmissionResult:
    decision: str
    reason: str
    risk: str
    slack: float


class AdmissionController:

    def decide(self, p50, p90, deadline, now,
               requested_cpu, requested_mem,
               available_cpu, available_mem):

        slack = float(deadline) - float(now)

        if p50 > slack:
            return AdmissionResult(
                "REJECT",
                "P50 runtime exceeds deadline slack",
                "HIGH",
                slack
            )

        if requested_cpu > available_cpu or requested_mem > available_mem:
            return AdmissionResult(
                "DEFER",
                "Insufficient resources",
                "HIGH" if p90 > slack else "MEDIUM",
                slack
            )

        if p90 > slack:
            risk = "HIGH"
        elif p90 > 0.8 * slack:
            risk = "MEDIUM"
        else:
            risk = "LOW"

        return AdmissionResult(
            "ADMIT",
            "Resources feasible and P50 fits deadline",
            risk,
            slack
        )
