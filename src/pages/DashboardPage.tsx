import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Brain,
  Play,
  RefreshCw,
  Server,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { extractErrorMessage, sentinelApi } from "@/services/api";
import type { DashboardOverview } from "@/types/sentinel";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { DataSourceBadge, StatusBadge } from "@/components/common/StatusBadge";
import { formatShortTime, formatTimestamp } from "@/lib/utils";

export function DashboardPage() {
  const [overview, setOverview] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [runningCycle, setRunningCycle] = useState(false);
  const [actionBanner, setActionBanner] = useState<string | null>(null);

  const fetchOverview = useCallback(async () => {
    setError(null);
    try {
      const data = await sentinelApi.getDashboardOverview();
      setOverview(data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchOverview();
  }, [fetchOverview]);

  const handleRunMonitoring = async (simulateAnomaly: boolean) => {
    setRunningCycle(true);
    setActionBanner(null);
    setError(null);
    try {
      const res = await sentinelApi.runMonitoring({ simulate_anomaly: simulateAnomaly });
      setActionBanner(
        `Simulated monitoring cycle checked ${res.services_checked} service(s), detected ${res.anomalies_detected} anomaly/anomalies, opened ${res.incidents_created} incident(s).`
      );
      await fetchOverview();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setRunningCycle(false);
    }
  };

  if (loading) return <LoadingState label="Loading Sentinel command overview..." />;
  if (error && !overview) return <ErrorState message={error} onRetry={() => void fetchOverview()} />;
  if (!overview) return null;

  const chartData = overview.metric_series.slice(-24).map((m) => ({
    time: formatShortTime(m.recorded_at),
    service: m.service_name,
    cpu: m.cpu_usage,
    memory: m.memory_usage,
    latency: m.response_time_ms,
  }));

  return (
    <div className="space-y-6">
      {/* Top command bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border border-zinc-800 bg-zinc-950 rounded-lg p-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2.5">
            <span className="text-xs font-mono uppercase text-zinc-400">Workspace Status</span>
            <StatusBadge value={overview.overall_status} />
            <Badge variant="subtle">
              DEMO: {overview.data_source_counts.DEMONSTRATION || 0} / LIVE:{" "}
              {overview.data_source_counts.REAL_TELEMETRY || 0}
            </Badge>
          </div>
          <p className="text-xs text-zinc-400">
            Monitoring cycles run on simulated demonstration services unless real telemetry is ingested via API.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => void fetchOverview()} disabled={runningCycle}>
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => void handleRunMonitoring(false)}
            disabled={runningCycle}
          >
            <Play className="h-3.5 w-3.5" />
            Run Tick
          </Button>
          <Button
            variant="default"
            size="sm"
            onClick={() => void handleRunMonitoring(true)}
            disabled={runningCycle}
          >
            <AlertTriangle className="h-3.5 w-3.5" />
            Simulate Anomaly
          </Button>
        </div>
      </div>

      {error && <ErrorState message={error} onRetry={() => void fetchOverview()} />}
      {actionBanner && (
        <div className="rounded-md border border-zinc-700 bg-zinc-950 px-4 py-3 text-xs font-mono text-white">
          {actionBanner}
        </div>
      )}

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="p-5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono uppercase text-zinc-400">Monitored Services</span>
              <Server className="h-4 w-4 text-zinc-400" />
            </div>
            <p className="mt-2 text-2xl font-mono font-bold">{overview.total_services}</p>
            <p className="mt-1 text-xs text-zinc-400">
              {overview.status_counts.HEALTHY} healthy · {overview.status_counts.WARNING} warning ·{" "}
              {overview.status_counts.CRITICAL + overview.status_counts.DOWN} critical/down
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono uppercase text-zinc-400">Active Incidents</span>
              <ShieldAlert className="h-4 w-4 text-zinc-400" />
            </div>
            <p className="mt-2 text-2xl font-mono font-bold">{overview.counters.active_incidents}</p>
            <p className="mt-1 text-xs text-zinc-400">
              {overview.counters.resolved_incidents} resolved of {overview.counters.total_incidents} total
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono uppercase text-zinc-400">Mean CPU / Memory</span>
              <Activity className="h-4 w-4 text-zinc-400" />
            </div>
            <p className="mt-2 text-2xl font-mono font-bold">
              {overview.averages.cpu_usage}% / {overview.averages.memory_usage}%
            </p>
            <p className="mt-1 text-xs text-zinc-400">
              Avg latency {overview.averages.response_time_ms} ms · Avail {overview.averages.availability_pct}%
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono uppercase text-zinc-400">Recovery Queue</span>
              <Wrench className="h-4 w-4 text-zinc-400" />
            </div>
            <p className="mt-2 text-2xl font-mono font-bold">{overview.counters.pending_recoveries}</p>
            <p className="mt-1 text-xs text-zinc-400">
              {overview.counters.unacknowledged_anomalies} unacknowledged anomalies
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Telemetry Chart & Latest AI Insight */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>CPU & Memory Utilization Trend</CardTitle>
            <CardDescription>Recent stored metric snapshots across your workspace services</CardDescription>
          </CardHeader>
          <CardContent>
            {chartData.length === 0 ? (
              <EmptyState
                title="No metric snapshots yet"
                description="Run a monitoring cycle or ingest live telemetry to populate trend charts."
              />
            ) : (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <CartesianGrid stroke="#27272a" strokeDasharray="3 3" />
                    <XAxis dataKey="time" stroke="#71717a" fontSize={11} />
                    <YAxis stroke="#71717a" fontSize={11} domain={[0, 100]} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#09090b",
                        border: "1px solid #3f3f46",
                        color: "#ffffff",
                        fontSize: "12px",
                      }}
                    />
                    <Line type="monotone" dataKey="cpu" name="CPU %" stroke="#ffffff" strokeWidth={2} dot={false} />
                    <Line
                      type="monotone"
                      dataKey="memory"
                      name="Memory %"
                      stroke="#a1a1aa"
                      strokeDasharray="4 4"
                      strokeWidth={1.75}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle className="flex items-center gap-2">
                <Brain className="h-4 w-4" />
                Latest AI Insight
              </CardTitle>
              {overview.latest_insight && (
                <Badge variant={overview.latest_insight.is_demonstration ? "subtle" : "solid"}>
                  {overview.latest_insight.is_demonstration ? "DEMO AI" : overview.latest_insight.provider}
                </Badge>
              )}
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            {overview.latest_insight ? (
              <>
                <p className="text-xs font-semibold text-white">{overview.latest_insight.title}</p>
                <p className="text-xs text-zinc-300 leading-relaxed">{overview.latest_insight.summary}</p>
                <p className="text-[11px] font-mono text-zinc-500">
                  Generated {formatTimestamp(overview.latest_insight.created_at)}
                </p>
                <Link to="/ai-insights">
                  <Button variant="outline" size="sm" className="w-full mt-2">
                    Open AI Insights Console
                  </Button>
                </Link>
              </>
            ) : (
              <EmptyState
                title="No AI insights yet"
                description="Generate an operational summary in AI Insights."
              />
            )}
          </CardContent>
        </Card>
      </div>

      {/* Services & Active Incidents */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Service Health Matrix</CardTitle>
              <CardDescription>Current telemetry snapshot per isolated service</CardDescription>
            </div>
            <Link to="/services">
              <Button variant="ghost" size="sm">View All</Button>
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {overview.services.length === 0 ? (
              <EmptyState title="No services registered" description="Add a service in the Services module." />
            ) : (
              overview.services.map((svc) => (
                <div
                  key={svc.id}
                  className="flex items-center justify-between rounded border border-zinc-900 bg-black p-3"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <p className="text-xs font-semibold text-white truncate">{svc.name}</p>
                      <DataSourceBadge source={svc.data_source} />
                    </div>
                    <p className="mt-1 text-[11px] font-mono text-zinc-400">
                      CPU {svc.cpu_usage}% · MEM {svc.memory_usage}% · {svc.response_time_ms}ms · {svc.network_traffic_mbps}Mbps
                    </p>
                  </div>
                  <StatusBadge value={svc.status} />
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Active Incidents</CardTitle>
              <CardDescription>Open, investigating, or recovering operational incidents</CardDescription>
            </div>
            <Link to="/incidents">
              <Button variant="ghost" size="sm">Manage</Button>
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {overview.active_incidents.length === 0 ? (
              <EmptyState
                title="No active incidents"
                description="All services are currently clear. Trigger 'Simulate Anomaly' to test the full pipeline."
              />
            ) : (
              overview.active_incidents.map((inc) => (
                <div
                  key={inc.id}
                  className="flex items-center justify-between rounded border border-zinc-900 bg-black p-3 gap-3"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-[11px] font-mono text-zinc-400">{inc.incident_code}</span>
                      <StatusBadge value={inc.severity} />
                    </div>
                    <p className="mt-1 text-xs font-semibold text-white truncate">{inc.title}</p>
                    <p className="text-[11px] text-zinc-400">
                      {inc.service_name} · Action: {inc.recommended_action}
                    </p>
                  </div>
                  <StatusBadge value={inc.status} />
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
