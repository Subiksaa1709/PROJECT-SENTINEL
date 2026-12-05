import { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { extractErrorMessage, sentinelApi } from "@/services/api";
import type { RecoveryVerificationRecord } from "@/types/sentinel";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { StatusBadge } from "@/components/common/StatusBadge";
import { formatTimestamp } from "@/lib/utils";

export function VerificationPage() {
  const [verifications, setVerifications] = useState<RecoveryVerificationRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadVerifications = useCallback(async () => {
    setError(null);
    try {
      const data = await sentinelApi.listVerifications();
      setVerifications(data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadVerifications();
  }, [loadVerifications]);

  if (loading) return <LoadingState label="Loading recovery verifications..." />;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-xs text-zinc-400">
            Post-recovery validation comparing pre-remediation and post-remediation simulated telemetry.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => void loadVerifications()}>
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </Button>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadVerifications()} />}

      {verifications.length === 0 ? (
        <EmptyState
          title="No recovery verifications yet"
          description="Execute an approved simulated recovery in Recovery Center and run Verify Recovery."
        />
      ) : (
        <div className="space-y-6">
          {verifications.map((ver) => {
            const before = ver.before_metrics || {};
            const after = ver.after_metrics || {};
            const comparisonData = [
              {
                metric: "CPU %",
                Before: Number(before.cpu_usage || 0),
                After: Number(after.cpu_usage || 0),
              },
              {
                metric: "Memory %",
                Before: Number(before.memory_usage || 0),
                After: Number(after.memory_usage || 0),
              },
              {
                metric: "Latency (x10 ms)",
                Before: Number((Number(before.response_time_ms || 0) / 10).toFixed(1)),
                After: Number((Number(after.response_time_ms || 0) / 10).toFixed(1)),
              },
            ];

            return (
              <Card key={ver.id}>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <CardTitle>{ver.service_name || ver.service_id}</CardTitle>
                      <StatusBadge value={ver.outcome} />
                      <Badge variant="subtle">SIMULATED</Badge>
                    </div>
                    <span className="text-[11px] font-mono text-zinc-400">
                      Verified {formatTimestamp(ver.verified_at)}
                    </span>
                  </div>
                  <CardDescription>{ver.summary}</CardDescription>
                </CardHeader>
                <CardContent className="grid gap-6 lg:grid-cols-2 items-center">
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={comparisonData}>
                        <CartesianGrid stroke="#27272a" strokeDasharray="3 3" />
                        <XAxis dataKey="metric" stroke="#71717a" fontSize={11} />
                        <YAxis stroke="#71717a" fontSize={11} />
                        <Tooltip
                          contentStyle={{ backgroundColor: "#09090b", border: "1px solid #3f3f46", color: "#fff" }}
                        />
                        <Legend />
                        <Bar dataKey="Before" fill="#52525b" radius={[3, 3, 0, 0]} />
                        <Bar dataKey="After" fill="#ffffff" radius={[3, 3, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>

                  <div className="grid grid-cols-2 gap-3 font-mono text-xs">
                    <div className="rounded border border-zinc-800 bg-black p-3 space-y-1.5">
                      <p className="text-[11px] uppercase text-zinc-500">Before Simulated Action</p>
                      <p>Status: {String(before.status || "—")}</p>
                      <p>CPU: {String(before.cpu_usage ?? "—")}%</p>
                      <p>Memory: {String(before.memory_usage ?? "—")}%</p>
                      <p>Latency: {String(before.response_time_ms ?? "—")} ms</p>
                    </div>
                    <div className="rounded border border-white/40 bg-black p-3 space-y-1.5">
                      <p className="text-[11px] uppercase text-zinc-400">After Verification</p>
                      <p>Status: {String(after.status || ver.service_status)}</p>
                      <p>CPU: {String(after.cpu_usage ?? "—")}%</p>
                      <p>Memory: {String(after.memory_usage ?? "—")}%</p>
                      <p>Latency: {String(after.response_time_ms ?? "—")} ms</p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
