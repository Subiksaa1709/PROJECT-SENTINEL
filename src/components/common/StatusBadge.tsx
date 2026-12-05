import { Badge } from "@/components/ui/badge";

export function StatusBadge({ value }: { value: string }) {
  const upper = value.toUpperCase();
  if (["CRITICAL", "DOWN", "FAILED", "REJECTED", "RECOVERY_FAILED"].includes(upper)) {
    return <Badge variant="solid">{upper}</Badge>;
  }
  if (["WARNING", "HIGH", "INVESTIGATING", "RECOVERING", "PENDING_APPROVAL", "RECOVERY_PARTIAL"].includes(upper)) {
    return <Badge variant="dashed">{upper}</Badge>;
  }
  if (["HEALTHY", "RESOLVED", "APPROVED", "EXECUTED", "RECOVERY_SUCCESSFUL", "CONFIRMED"].includes(upper)) {
    return <Badge variant="outline">{upper}</Badge>;
  }
  return <Badge variant="subtle">{upper}</Badge>;
}

export function DataSourceBadge({ source }: { source: string }) {
  if (source === "REAL_TELEMETRY") {
    return <Badge variant="solid">LIVE TELEMETRY</Badge>;
  }
  return <Badge variant="subtle">DEMONSTRATION</Badge>;
}
