from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional, Tuple
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.database.models import AIInsight, Anomaly, Incident, Service, User
from app.schemas.ai import AIGenerateRequest


def _resolve_ai_config(user: User) -> Tuple[str, str, str, str]:
    settings = get_settings()
    provider = (user.ai_provider or settings.ai_provider or "demonstration").lower()
    api_key = user.ai_api_key or settings.ai_api_key or ""
    model = user.ai_model or settings.ai_model or ""
    base_url = user.ai_base_url or settings.ai_base_url or ""
    return provider, api_key, model, base_url


def _parse_llm_json(raw_text: str) -> Dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return json.loads(cleaned)


async def _call_llm_provider(
    *,
    provider: str,
    api_key: str,
    model: str,
    base_url: str,
    prompt: str,
) -> Optional[Dict[str, Any]]:
    """Call configured external LLM API and parse structured JSON response."""
    if not api_key or provider == "demonstration":
        return None

    system_instruction = (
        "You are Project Sentinel's AIOps engineering assistant. "
        "Respond strictly with valid JSON containing keys: "
        "\"title\" (string), \"summary\" (string), \"recommendations\" (array of 3-5 concise strings), "
        "and \"confidence_note\" (string explicitly stating whether evidence is conclusive or a hypothesis). "
        "Never claim a root cause is confirmed unless explicit supporting telemetry proves it."
    )

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            if provider in ("openai", "openai_compatible"):
                endpoint = (base_url.rstrip("/") if base_url else "https://api.openai.com/v1") + "/chat/completions"
                used_model = model or "gpt-4o-mini"
                resp = await client.post(
                    endpoint,
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json={
                        "model": used_model,
                        "messages": [
                            {"role": "system", "content": system_instruction},
                            {"role": "user", "content": prompt},
                        ],
                        "response_format": {"type": "json_object"},
                        "temperature": 0.2,
                    },
                )
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                parsed = _parse_llm_json(content)
                parsed["_model"] = used_model
                return parsed

            if provider == "anthropic":
                used_model = model or "claude-3-5-sonnet-latest"
                resp = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": used_model,
                        "max_tokens": 700,
                        "system": system_instruction,
                        "messages": [{"role": "user", "content": prompt}],
                    },
                )
                resp.raise_for_status()
                text_block = resp.json()["content"][0]["text"]
                parsed = _parse_llm_json(text_block)
                parsed["_model"] = used_model
                return parsed

            if provider == "gemini":
                used_model = model or "gemini-2.0-flash"
                endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{used_model}:generateContent?key={api_key}"
                resp = await client.post(
                    endpoint,
                    headers={"Content-Type": "application/json"},
                    json={
                        "contents": [{"parts": [{"text": f"{system_instruction}\n\n{prompt}"}]}],
                        "generationConfig": {"responseMimeType": "application/json"},
                    },
                )
                resp.raise_for_status()
                text_block = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                parsed = _parse_llm_json(text_block)
                parsed["_model"] = used_model
                return parsed
    except Exception as exc:
        logger.warning("LLM provider call failed (%s); falling back to demonstration insight: %s", provider, exc)
        return None

    return None


def _build_demonstration_insight(
    *,
    insight_type: str,
    service: Optional[Service],
    incident: Optional[Incident],
    anomaly: Optional[Anomaly],
    services: List[Service],
    open_incidents: List[Incident],
    fallback_reason: str,
) -> Dict[str, Any]:
    svc_label = service.name if service else "workspace services"
    if insight_type == "ANOMALY_EXPLANATION" and anomaly is not None:
        return {
            "title": f"[DEMO AI] Anomaly Explanation: {anomaly.metric_name} on {svc_label}",
            "summary": (
                f"Demonstration AI explanation: {anomaly.explanation} "
                f"Observed value {anomaly.observed_value} deviated from expected {anomaly.expected_threshold}."
            ),
            "recommendations": [
                f"Correlate {anomaly.metric_name} spike with recent deployments or traffic surges on {svc_label}.",
                "Inspect operational logs around the detection timestamp for upstream retry loops.",
                "If degradation persists, initiate an approval-gated simulated recovery workflow.",
            ],
            "confidence_note": f"Hypothesis only ({fallback_reason}). Not a confirmed root cause without log/trace corroboration.",
        }

    if insight_type in ("INCIDENT_ANALYSIS", "ROOT_CAUSE_HYPOTHESIS", "RECOVERY_RECOMMENDATION") and incident is not None:
        return {
            "title": f"[DEMO AI] {insight_type.replace('_', ' ').title()}: {incident.incident_code}",
            "summary": (
                f"Demonstration AI analysis for {incident.incident_code} ({incident.severity}, status={incident.status}) "
                f"affecting {svc_label}. Current evidence suggests: {incident.description}"
            ),
            "recommendations": [
                f"Recommended simulated recovery action: {incident.recommended_action}.",
                "Move incident status to INVESTIGATING and review metric history before approval.",
                "Execute simulated recovery only after explicit approval and verify post-recovery metrics.",
            ],
            "confidence_note": f"Probable hypothesis ({incident.confidence_level} confidence; {fallback_reason}). Requires verification before confirmation.",
        }

    if insight_type == "PERFORMANCE_RECOMMENDATION":
        target_pool = [service] if service else services
        highest_cpu = max(target_pool, key=lambda s: s.cpu_usage, default=None)
        highest_lat = max(target_pool, key=lambda s: s.response_time_ms, default=None)
        return {
            "title": f"[DEMO AI] Performance Optimization Brief: {svc_label}",
            "summary": (
                f"Demonstration AI performance review across {len(target_pool)} service(s). "
                + (
                    f"Peak CPU observed on {highest_cpu.name} ({highest_cpu.cpu_usage}%); "
                    f"highest latency on {highest_lat.name} ({highest_lat.response_time_ms}ms)."
                    if highest_cpu and highest_lat
                    else "No service telemetry snapshots available yet."
                )
            ),
            "recommendations": [
                "Profile connection pooling and slow downstream queries on the highest-latency service.",
                "Review worker concurrency limits to prevent CPU saturation under burst traffic.",
                "Track p95/p99 latency before and after simulated load reduction.",
            ],
            "confidence_note": f"Demonstration heuristic performance guidance ({fallback_reason}).",
        }

    unhealthy = [s for s in services if s.status != "HEALTHY"]
    return {
        "title": f"[DEMO AI] Operational Summary ({len(services)} Services)",
        "summary": (
            f"Demonstration AI summary: {len(services)} total service(s) monitored, "
            f"{len(unhealthy)} unhealthy/degraded, and {len(open_incidents)} active incident(s)."
        ),
        "recommendations": [
            "Review unhealthy services and prioritize CRITICAL or HIGH severity incidents first."
            if unhealthy
            else "All services are currently healthy; continue periodic monitoring checks.",
            "Compare DEMONSTRATION telemetry vs REAL_TELEMETRY badges before making operational decisions.",
            "Configure a live LLM API key in Settings to enable external model-backed analysis.",
        ],
        "confidence_note": f"Demonstration heuristic summary ({fallback_reason}).",
    }


async def generate_ai_insight(db: Session, user: User, payload: AIGenerateRequest) -> AIInsight:
    service = (
        db.scalar(select(Service).where(Service.id == payload.service_id, Service.user_id == user.id))
        if payload.service_id
        else None
    )
    incident = (
        db.scalar(select(Incident).where(Incident.id == payload.incident_id, Incident.user_id == user.id))
        if payload.incident_id
        else None
    )
    anomaly = (
        db.scalar(select(Anomaly).where(Anomaly.id == payload.anomaly_id, Anomaly.user_id == user.id))
        if payload.anomaly_id
        else None
    )

    services = db.scalars(select(Service).where(Service.user_id == user.id)).all()
    open_incidents = db.scalars(
        select(Incident).where(
            Incident.user_id == user.id,
            Incident.status.in_(("OPEN", "INVESTIGATING", "RECOVERING")),
        )
    ).all()

    context_blob = {
        "insight_type": payload.insight_type,
        "custom_prompt": payload.custom_prompt,
        "services": [
            {
                "name": s.name,
                "status": s.status,
                "cpu_usage": s.cpu_usage,
                "memory_usage": s.memory_usage,
                "response_time_ms": s.response_time_ms,
                "data_source": s.data_source,
            }
            for s in services
        ],
        "target_service": service.name if service else None,
        "target_incident": (
            {
                "code": incident.incident_code,
                "title": incident.title,
                "severity": incident.severity,
                "status": incident.status,
                "description": incident.description,
            }
            if incident
            else None
        ),
        "target_anomaly": (
            {
                "metric_name": anomaly.metric_name,
                "observed_value": anomaly.observed_value,
                "expected_threshold": anomaly.expected_threshold,
                "explanation": anomaly.explanation,
            }
            if anomaly
            else None
        ),
    }

    provider, api_key, model, base_url = _resolve_ai_config(user)
    prompt = f"Analyze the following Project Sentinel operational telemetry and produce {payload.insight_type}:\n{json.dumps(context_blob, indent=2)}"

    llm_result = await _call_llm_provider(
        provider=provider,
        api_key=api_key,
        model=model,
        base_url=base_url,
        prompt=prompt,
    )

    is_demo = llm_result is None
    if llm_result is not None:
        title = str(llm_result.get("title") or f"AI {payload.insight_type}")
        summary = str(llm_result.get("summary") or "")
        recs = [str(r) for r in (llm_result.get("recommendations") or [])][:6]
        confidence_note = str(
            llm_result.get("confidence_note")
            or "AI-generated hypothesis based on provided telemetry; verify supporting evidence before confirming."
        )
        used_provider = provider
        used_model = str(llm_result.get("_model") or model or "configured-llm")
    else:
        reason = (
            "No external LLM API key configured"
            if not api_key or provider == "demonstration"
            else f"Fallback after {provider} provider request failed"
        )
        demo = _build_demonstration_insight(
            insight_type=payload.insight_type,
            service=service,
            incident=incident,
            anomaly=anomaly,
            services=services,
            open_incidents=open_incidents,
            fallback_reason=reason,
        )
        title = demo["title"]
        summary = demo["summary"]
        recs = demo["recommendations"]
        confidence_note = demo["confidence_note"]
        used_provider = "demonstration"
        used_model = "sentinel-deterministic-fallback"

    insight = AIInsight(
        user_id=user.id,
        service_id=service.id if service else (incident.service_id if incident else None),
        incident_id=incident.id if incident else None,
        anomaly_id=anomaly.id if anomaly else None,
        insight_type=payload.insight_type,
        title=title,
        summary=summary,
        recommendations=recs,
        confidence_note=confidence_note,
        provider=used_provider,
        model_name=used_model,
        is_demonstration=is_demo,
        evidence_refs={
            "services_evaluated": len(services),
            "active_incidents": len(open_incidents),
            "incident_id": str(incident.id) if incident else None,
            "anomaly_id": str(anomaly.id) if anomaly else None,
        },
        created_at=datetime.now(timezone.utc),
    )
    db.add(insight)
    db.commit()
    db.refresh(insight)
    return insight
