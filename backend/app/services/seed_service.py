from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.database.models import (
    AIInsight,
    InfrastructureMetric,
    OperationalLog,
    Service,
    SystemEvent,
    User,
)


STARTER_SERVICES = [
    {
        "service_key": "svc-auth-api",
        "name": "Authentication API",
        "description": "JWT issuance, Argon2 credential verification, and session gateway.",
        "environment": "production",
        "tier": "gateway",
        "dependencies_json": ["svc-telemetry-worker"],
        "cpu_usage": 34.0,
        "memory_usage": 48.0,
        "network_traffic_mbps": 142.0,
        "response_time_ms": 118.0,
        "availability_pct": 99.99,
    },
    {
        "service_key": "svc-orders-engine",
        "name": "Order Processing Engine",
        "description": "Core transactional order orchestration and ledger settlement worker.",
        "environment": "production",
        "tier": "core",
        "dependencies_json": ["svc-auth-api", "svc-notification-relay"],
        "cpu_usage": 42.0,
        "memory_usage": 54.0,
        "network_traffic_mbps": 215.0,
        "response_time_ms": 164.0,
        "availability_pct": 99.95,
    },
    {
        "service_key": "svc-telemetry-worker",
        "name": "Telemetry Ingestion Worker",
        "description": "High-throughput metrics aggregation and log ingestion pipeline.",
        "environment": "production",
        "tier": "data",
        "dependencies_json": [],
        "cpu_usage": 38.0,
        "memory_usage": 51.0,
        "network_traffic_mbps": 290.0,
        "response_time_ms": 142.0,
        "availability_pct": 99.97,
    },
    {
        "service_key": "svc-notification-relay",
        "name": "Notification Relay Service",
        "description": "Asynchronous alert dispatch and incident webhook fan-out service.",
        "environment": "production",
        "tier": "messaging",
        "dependencies_json": ["svc-auth-api"],
        "cpu_usage": 26.0,
        "memory_usage": 39.0,
        "network_traffic_mbps": 88.0,
        "response_time_ms": 95.0,
        "availability_pct": 100.0,
    },
]


def seed_user_workspace(db: Session, user: User) -> None:
    """Create isolated starter demonstration services and baseline telemetry for a new user."""
    now = datetime.now(timezone.utc)
    created_services: list[Service] = []

    for spec in STARTER_SERVICES:
        svc = Service(
            user_id=user.id,
            service_key=spec["service_key"],
            name=spec["name"],
            description=spec["description"],
            environment=spec["environment"],
            tier=spec["tier"],
            dependencies_json=spec["dependencies_json"],
            status="HEALTHY",
            cpu_usage=spec["cpu_usage"],
            memory_usage=spec["memory_usage"],
            network_traffic_mbps=spec["network_traffic_mbps"],
            response_time_ms=spec["response_time_ms"],
            availability_pct=spec["availability_pct"],
            data_source="DEMONSTRATION",
            is_active=True,
            last_checked_at=now,
        )
        db.add(svc)
        created_services.append(svc)

    db.flush()

    # Seed 6 historical demonstration snapshots per service so charts render immediately
    for svc in created_services:
        for step in range(5, -1, -1):
            ts = now - timedelta(minutes=step * 5)
            jitter = (step % 3) - 1
            metric = InfrastructureMetric(
                user_id=user.id,
                service_id=svc.id,
                status="HEALTHY",
                cpu_usage=max(10.0, round(svc.cpu_usage + jitter * 2.5, 2)),
                memory_usage=max(15.0, round(svc.memory_usage + jitter * 1.8, 2)),
                network_traffic_mbps=max(20.0, round(svc.network_traffic_mbps + jitter * 12.0, 2)),
                response_time_ms=max(40.0, round(svc.response_time_ms + jitter * 8.0, 2)),
                availability_pct=svc.availability_pct,
                data_source="DEMONSTRATION",
                metadata_json={"seed": True, "label": "Baseline demonstration telemetry"},
                recorded_at=ts,
            )
            db.add(metric)

        db.add(
            OperationalLog(
                user_id=user.id,
                service_id=svc.id,
                level="INFO",
                source=svc.service_key,
                message=f"[DEMO] Initialized baseline health check for {svc.name} (status=HEALTHY).",
                context_json={"service_key": svc.service_key, "demo": True},
                data_source="DEMONSTRATION",
                logged_at=now,
            )
        )

    db.add(
        SystemEvent(
            user_id=user.id,
            service_id=None,
            event_type="WORKSPACE_INITIALIZED",
            severity="INFO",
            title="Isolated Operator Workspace Provisioned",
            details=(
                "Created 4 demonstration services with baseline snapshots. "
                "You can register real services, ingest live telemetry via API, or run simulated monitoring cycles."
            ),
            payload_json={"services_count": len(created_services), "data_source": "DEMONSTRATION"},
            data_source="DEMONSTRATION",
            occurred_at=now,
        )
    )

    db.add(
        AIInsight(
            user_id=user.id,
            insight_type="OPERATIONAL_SUMMARY",
            title="Baseline Workspace Readiness Summary (Demonstration)",
            summary=(
                "All 4 demonstration services are operating within healthy baseline thresholds. "
                "No anomalies or active incidents are present. Configure an LLM API provider in Settings "
                "to switch from demonstration AI output to live model analysis."
            ),
            recommendations=[
                "Run a monitoring cycle with anomaly simulation to verify end-to-end detection and recovery.",
                "Ingest real service telemetry via POST /api/monitoring/ingest for live infrastructure tracking.",
                "Configure AI_PROVIDER and AI_API_KEY in Settings or backend .env for live LLM insights.",
            ],
            confidence_note="Demonstration baseline summary generated from seeded starter telemetry.",
            provider="demonstration",
            model_name="sentinel-deterministic-fallback",
            is_demonstration=True,
            evidence_refs={"services_checked": len(created_services), "data_source": "DEMONSTRATION"},
            created_at=now,
        )
    )
