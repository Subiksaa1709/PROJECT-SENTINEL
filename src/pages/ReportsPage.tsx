import { useCallback, useEffect, useState } from "react";
import { Download, RefreshCw } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { extractErrorMessage, sentinelApi } from "@/services/api";
import type { ReportSummary } from "@/types/sentinel";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ErrorState, LoadingState } from "@/components/common/StateViews";
import { DataSourceBadge, StatusBadge } from "@/components/common/StatusBadge";

export function ReportsPage() {
  const [summary, setSummary] = useState<ReportSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);

  const loadSummary = useCallback(async () => {
    setError(null);
    try {
      const data = await sentinelApi.getReportSummary();
      setSummary(data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  const handleExport = async (scope: "incidents" | "metrics" | "recovery") => {
    setExporting(scope);
    setError(null);
    try {
      await sentinelApi.downloadReportCsv(scope);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setExporting(null);
    }
  };

  if (loading) return <LoadingState label="Generating operational reports..." />;
  if (error && !summary) return <ErrorState message={error} onRetry={() => void loadSummary()} />;
  if (!summary) return null;

  const severityData = Object.entries(summary.incidents_by_severity).map(([name, count]) => ({
    name,
    count,
  }));
  const statusData = Object.entries(summary.incidents_by_status).map(([name, count]) => ({
    name,
    count,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="default"
            size="sm"
            disabled={exporting !== null}
            onClick={() => void handleExport("incidents")}
          >
            <Download className="h-3.5 w-3.5" />
            {exporting === "incidents" ? "Exporting..." : "Export Incidents CSV"}
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={exporting !== null}
            onClick={() => void handleExport("metrics")}
          >
            <Download className="h-3.5 w-3.5" />
            {exporting === "metrics" ? "Exporting..." : "Export Metrics CSV"}
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={exporting !== null}
            onClick={() => void handleExport("recovery")}
          >
            <Download className="h-3.5 w-3.5" />
            {exporting === "recovery" ? "Exporting..." : "Export Recovery CSV"}
          </Button>
        </div>

        <Button variant="ghost" size="sm" onClick={() => void loadSummary()}>
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </Button>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadSummary()} />}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="p-5">
            <p className="text-[11px] font-mono uppercase text-zinc-400">Mean Time To Resolve</p>
            <p className="mt-2 text-2xl font-mono font-bold">{summary.mttr_minutes} min</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-5">
            <p className="text-[11px] font-mono uppercase text-zinc-400">Recovery Verification Rate</p>
            <p className="mt-2 text-2xl font-mono font-bold">{summary.recovery_success_rate_pct}%</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-5">
            <p className="text-[11px] font-mono uppercase text-zinc-400">Total Incidents / Anomalies</p>
            <p className="mt-2 text-2xl font-mono font-bold">
              {summary.totals.incidents} / {summary.totals.anomalies}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-5">
            <p className="text-[11px] font-mono uppercase text-zinc-400">AI Insights / Recoveries</p>
            <p className="mt-2 text-2xl font-mono font-bold">
              {summary.totals.ai_insights} / {summary.totals.simulated_recoveries}
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Incidents by Severity</CardTitle>
          </CardHeader>
          <CardContent className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={severityData}>
                <CartesianGrid stroke="#27272a" strokeDasharray="3 3" />
                <XAxis dataKey="name" stroke="#71717a" fontSize={11} />
                <YAxis stroke="#71717a" fontSize={11} allowDecimals={false} />
                <Tooltip contentStyle={{ backgroundColor: "#09090b", border: "1px solid #3f3f46", color: "#fff" }} />
                <Bar dataKey="count" fill="#ffffff" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Incidents by Status</CardTitle>
          </CardHeader>
          <CardContent className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={statusData}>
                <CartesianGrid stroke="#27272a" strokeDasharray="3 3" />
                <XAxis dataKey="name" stroke="#71717a" fontSize={11} />
                <YAxis stroke="#71717a" fontSize={11} allowDecimals={false} />
                <Tooltip contentStyle={{ backgroundColor: "#09090b", border: "1px solid #3f3f46", color: "#fff" }} />
                <Bar dataKey="count" fill="#a1a1aa" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Service Reliability Breakdown</CardTitle>
          <CardDescription>Per-service telemetry and incident counts</CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Service</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Origin</TableHead>
                <TableHead>CPU</TableHead>
                <TableHead>Memory</TableHead>
                <TableHead>Latency</TableHead>
                <TableHead>Incidents</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {summary.service_breakdown.map((row) => (
                <TableRow key={row.service_id}>
                  <TableCell className="font-medium text-white">{row.name}</TableCell>
                  <TableCell><StatusBadge value={row.status} /></TableCell>
                  <TableCell><DataSourceBadge source={row.data_source} /></TableCell>
                  <TableCell className="font-mono">{row.cpu_usage}%</TableCell>
                  <TableCell className="font-mono">{row.memory_usage}%</TableCell>
                  <TableCell className="font-mono">{row.response_time_ms}ms</TableCell>
                  <TableCell className="font-mono">{row.incident_count}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
