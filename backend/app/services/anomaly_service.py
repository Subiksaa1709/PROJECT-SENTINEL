from dataclasses import dataclass
from datetime import datetime, timezone
import math
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.models import Anomaly, InfrastructureMetric, Service, User


@dataclass
class ThresholdSpec:
    warning: float
    high: float
    critical: float
    spike_delta: float
    spike_ratio: Optional[float] = None


def calculate_stats(values: List[float]) -> Dict[str, float]:
    if not values:
        return {"mean": 0.0, "std_dev": 0.0, "count": 0}
    count = len(values)
    mean = sum(values) / count
    variance = sum((v - mean) ** 2 for v in values) / count
    return {
        "mean": round(mean, 2),
        "std_dev": round(math.sqrt(variance), 2),
        "count": count,
    }


def _get_thresholds(user: User) -> Dict[str, ThresholdSpec]:
    settings = get_settings()
    prefs = user.preferences_json or {}
    cpu_warn = float(prefs.get("cpu_warning_threshold", settings.cpu_warning_threshold))
    cpu_crit = float(prefs.get("cpu_critical_threshold", settings.cpu_critical_threshold))
    mem_warn = float(prefs.get("memory_warning_threshold", settings.memory_warning_threshold))
    mem_crit = float(prefs.get("memory_critical_threshold", settings.memory_critical_threshold))
    resp_warn = float(prefs.get("response_warning_threshold", settings.response_warning_threshold))
    resp_crit = float(prefs.get("response_critical_threshold", settings.response_critical_threshold))

    return {
        "cpu_usage": ThresholdSpec(
            warning=cpu_warn,
            high=round((cpu_warn + cpu_crit) / 2, 1),
            critical=cpu_crit,
            spike_delta=settings.cpu_spike_delta,
        ),
        "memory_usage": ThresholdSpec(
            warning=mem_warn,
            high=round((mem_warn + mem_crit) / 2, 1),
            critical=mem_crit,
            spike_delta=settings.memory_spike_delta,
        ),
        "response_time_ms": ThresholdSpec(
            warning=resp_warn,
            high=round((resp_warn + resp_crit) / 2, 1),
            critical=resp_crit,
            spike_delta=settings.response_spike_delta,
            spike_ratio=settings.response_spike_ratio,
        ),
        "network_traffic_mbps": ThresholdSpec(
            warning=settings.network_warning_threshold,
            high=settings.network_high_threshold,
            critical=settings.network_critical_threshold,
            spike_delta=settings.network_spike_delta,
        ),
    }


def _evaluate_numeric_metric(
    *,
    user_id,
    service: Service,
    metric_name: str,
    label: str,
    unit: str,
    observed_value: float,
    spec: ThresholdSpec,
    recent_values: List[float],
    now: datetime,
) -> Optional[Anomaly]:
    stats = calculate_stats(recent_values)
    has_baseline = stats["count"] >= 2
    delta_from_mean = round(observed_value - stats["mean"], 2) if has_baseline else 0.0

    severity: Optional[str] = None
    expected_threshold = spec.warning
    reasons: List[str] = []

    if observed_value >= spec.critical:
        severity = "CRITICAL"
        expected_threshold = spec.critical
        reasons.append(f"{label} ({observed_value}{unit}) exceeded critical threshold ({spec.critical}{unit})")
    elif observed_value >= spec.high:
        severity = "HIGH"
        expected_threshold = spec.high
        reasons.append(f"{label} ({observed_value}{unit}) exceeded high threshold ({spec.high}{unit})")
    elif observed_value >= spec.warning:
        severity = "MEDIUM"
        expected_threshold = spec.warning
        reasons.append(f"{label} ({observed_value}{unit}) exceeded warning threshold ({spec.warning}{unit})")

    is_spike_delta = has_baseline and delta_from_mean >= spec.spike_delta
    is_spike_ratio = (
        has_baseline
        and spec.spike_ratio is not None
        and stats["mean"] > 0
        and observed_value >= stats["mean"] * spec.spike_ratio
    )
    if is_spike_delta or is_spike_ratio:
        reasons.append(
            f"sudden jump of +{delta_from_mean}{unit} above rolling mean ({stats['mean']}{unit}, stdDev {stats['std_dev']}{unit})"
        )
        if severity is None:
            severity = "LOW"
            expected_threshold = round(stats["mean"] + spec.spike_delta, 2)

    if severity is None:
        return None

    return Anomaly(
        user_id=user_id,
        service_id=service.id,
        metric_name=metric_name,
        observed_value=f"{observed_value}{unit}",
        expected_threshold=f"{expected_threshold}{unit}",
        severity=severity,
        issue_key=f"{service.service_key}:{metric_name}",
        explanation="; ".join(reasons) + ".",
        statistical_context={
            "mean": stats["mean"],
            "std_dev": stats["std_dev"],
            "sample_count": stats["count"],
            "delta_from_mean": delta_from_mean,
            "numeric_observed": observed_value,
            "numeric_threshold": expected_threshold,
        },
        is_acknowledged=False,
        data_source=service.data_source,
        detected_at=now,
    )


def detect_and_persist_anomalies(
    db: Session,
    user: User,
    service: Service,
    prior_metrics: List[InfrastructureMetric],
) -> List[Anomaly]:
    """Detect anomalies on a service's latest metrics and persist them for the user."""
    now = datetime.now(timezone.utc)
    anomalies: List[Anomaly] = []

    if service.status == "DOWN":
        ano = Anomaly(
            user_id=user.id,
            service_id=service.id,
            metric_name="serviceAvailability",
            observed_value="DOWN",
            expected_threshold="HEALTHY",
            severity="CRITICAL",
            issue_key=f"{service.service_key}:serviceAvailability",
            explanation=f"Service {service.name} ({service.service_key}) is unavailable (status is DOWN).",
            statistical_context={"availability_pct": service.availability_pct},
            is_acknowledged=False,
            data_source=service.data_source,
            detected_at=now,
        )
        db.add(ano)
        anomalies.append(ano)
        db.flush()
        return anomalies

    thresholds = _get_thresholds(user)
    recent = prior_metrics[-5:]

    metric_specs = [
        (
            "response_time_ms",
            "Response time",
            "ms",
            service.response_time_ms,
            thresholds["response_time_ms"],
            [m.response_time_ms for m in recent if m.response_time_ms > 0],
        ),
        (
            "cpu_usage",
            "CPU utilization",
            "%",
            service.cpu_usage,
            thresholds["cpu_usage"],
            [m.cpu_usage for m in recent],
        ),
        (
            "memory_usage",
            "Memory utilization",
            "%",
            service.memory_usage,
            thresholds["memory_usage"],
            [m.memory_usage for m in recent],
        ),
        (
            "network_traffic_mbps",
            "Network traffic",
            "Mbps",
            service.network_traffic_mbps,
            thresholds["network_traffic_mbps"],
            [m.network_traffic_mbps for m in recent],
        ),
    ]

    for metric_name, label, unit, observed, spec, recent_vals in metric_specs:
        ano = _evaluate_numeric_metric(
            user_id=user.id,
            service=service,
            metric_name=metric_name,
            label=label,
            unit=unit,
            observed_value=round(observed, 2),
            spec=spec,
            recent_values=recent_vals,
            now=now,
        )
        if ano is not None:
            db.add(ano)
            anomalies.append(ano)

    if anomalies:
        db.flush()
    return anomalies
