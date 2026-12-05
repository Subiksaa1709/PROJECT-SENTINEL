import React, { useCallback, useEffect, useState } from "react";
import { Activity, Play, Radio, RefreshCw, Search } from "lucide-react";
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
import type {
  MetricSnapshot,
  OperationalLog,
  ServiceRecord,
  SystemEvent,
} from "@/types/sentinel";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, SelectNative } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/primitives";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { DataSourceBadge, StatusBadge } from "@/components/common/StatusBadge";
import { formatShortTime, formatTimestamp } from "@/lib/utils";

export function MonitoringPage() {
  const [services, setServices] = useState<ServiceRecord[]>([]);
  const [metrics, setMetrics] = useState<MetricSnapshot[]>([]);
  const [logs, setLogs] = useState<OperationalLog[]>([]);
  const [events, setEvents] = useState<SystemEvent[]>([]);
  const [selectedServiceId, setSelectedServiceId] = useState<string>("");
  const [logLevel, setLogLevel] = useState<string>("");
  const [logQuery, setLogQuery] = useState<string>("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Real telemetry ingestion form state
  const [ingestServiceId, setIngestServiceId] = useState("");
  const [cpuInput, setCpuInput] = useState("42");
  const [memInput, setMemInput] = useState("55");
  const [netInput, setNetInput] = useState("180");
  const [respInput, setRespInput] = useState("145");
  const [availInput, setAvailInput] = useState("99.95");

  const loadData = useCallback(async () => {
    setError(null);
    try {
      const [svcList, metricList, logList, eventList] = await Promise.all([
        sentinelApi.listServices(),
        sentinelApi.listMetrics({
          service_id: selectedServiceId || undefined,
          limit: 120,
        }),
        sentinelApi.listLogs({
          service_id: selectedServiceId || undefined,
          level: logLevel || undefined,
          q: logQuery || undefined,
          limit: 80,
        }),
        sentinelApi.listEvents({
          service_id: selectedServiceId || undefined,
          limit: 60,
        }),
      ]);
      setServices(svcList);
      setMetrics(metricList);
      setLogs(logList);
      setEvents(eventList);
      if (svcList.length > 0) {
        setIngestServiceId((prev) => prev || svcList[0].id);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [selectedServiceId, logLevel, logQuery]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleSimulatedRun = async (simulateAnomaly: boolean) => {
    setSubmitting(true);
    setStatusMessage(null);
    setError(null);
    try {
      const res = await sentinelApi.runMonitoring({
        simulate_anomaly: simulateAnomaly,
        target_service_id: selectedServiceId || undefined,
      });
      setStatusMessage(
        `Simulated monitoring cycle completed: ${res.services_checked} services checked, ${res.anomalies_detected} anomalies detected.`
      );
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleIngestTelemetry = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ingestServiceId) return;
    setSubmitting(true);
    setStatusMessage(null);
    setError(null);
    try {
      const res = await sentinelApi.ingestTelemetry({
        service_id: ingestServiceId,
        cpu_usage: Number(cpuInput),
        memory_usage: Number(memInput),
        network_traffic_mbps: Number(netInput),
        response_time_ms: Number(respInput),
        availability_pct: Number(availInput),
      });
      setStatusMessage(
        `Real telemetry ingested (status=${res.status}, anomalies=${res.anomalies_detected}).`
      );
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingState label="Loading monitoring streams..." />;

  const chartData = metrics.slice(-40).map((m) => ({
    time: formatShortTime(m.recorded_at),
    cpu: m.cpu_usage,
    memory: m.memory_usage,
    network: m.network_traffic_mbps,
    latency: m.response_time_ms,
  }));

  return (
    <div className="space-y-6">
      {/* Filter & Simulation Controls */}
      <Card>
        <CardContent className="p-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-3">
            <div className="w-60">
              <SelectNative
                aria-label="Filter by service"
                value={selectedServiceId}
                onChange={(e) => setSelectedServiceId(e.target.value)}
              >
                <option value="">All Services</option>
                {services.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.data_source})
                  </option>
                ))}
              </SelectNative>
            </div>
            <Button variant="outline" size="sm" onClick={() => void loadData()}>
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </Button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => void handleSimulatedRun(false)}
              disabled={submitting}
            >
              <Play className="h-3.5 w-3.5" />
              Simulated Tick
            </Button>
            <Button
              variant="default"
              size="sm"
              onClick={() => void handleSimulatedRun(true)}
              disabled={submitting}
            >
              <Activity className="h-3.5 w-3.5" />
              Inject Simulated Anomaly
            </Button>
          </div>
        </CardContent>
      </Card>

      {error && <ErrorState message={error} onRetry={() => void loadData()} />}
      {statusMessage && (
        <div className="rounded border border-zinc-700 bg-zinc-950 p-3 text-xs font-mono text-white">
          {statusMessage}
        </div>
      )}

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>CPU & Memory Telemetry (%)</CardTitle>
            <CardDescription>Persisted snapshots across selected services</CardDescription>
          </CardHeader>
          <CardContent>
            {chartData.length === 0 ? (
              <EmptyState title="No metrics available" description="Run a monitoring cycle or ingest telemetry." />
            ) : (
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <CartesianGrid stroke="#27272a" strokeDasharray="3 3" />
                    <XAxis dataKey="time" stroke="#71717a" fontSize={11} />
                    <YAxis stroke="#71717a" fontSize={11} domain={[0, 100]} />
                    <Tooltip
                      contentStyle={{ backgroundColor: "#09090b", border: "1px solid #3f3f46", color: "#fff" }}
                    />
                    <Line type="monotone" dataKey="cpu" name="CPU %" stroke="#ffffff" strokeWidth={2} dot={false} />
                    <Line
                      type="monotone"
                      dataKey="memory"
                      name="Memory %"
                      stroke="#a1a1aa"
                      strokeDasharray="4 4"
                      strokeWidth={1.5}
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
            <CardTitle>API Latency (ms) & Network (Mbps)</CardTitle>
            <CardDescription>Response latency and network throughput trends</CardDescription>
          </CardHeader>
          <CardContent>
            {chartData.length === 0 ? (
              <EmptyState title="No metrics available" description="Run a monitoring cycle or ingest telemetry." />
            ) : (
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <CartesianGrid stroke="#27272a" strokeDasharray="3 3" />
                    <XAxis dataKey="time" stroke="#71717a" fontSize={11} />
                    <YAxis stroke="#71717a" fontSize={11} />
                    <Tooltip
                      contentStyle={{ backgroundColor: "#09090b", border: "1px solid #3f3f46", color: "#fff" }}
                    />
                    <Line type="monotone" dataKey="latency" name="Latency ms" stroke="#ffffff" strokeWidth={2} dot={false} />
                    <Line
                      type="monotone"
                      dataKey="network"
                      name="Network Mbps"
                      stroke="#71717a"
                      strokeDasharray="3 3"
                      strokeWidth={1.5}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Real Telemetry Ingestion Form */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Radio className="h-4 w-4" />
            Ingest Live Infrastructure Telemetry (REAL_TELEMETRY)
          </CardTitle>
          <CardDescription>
            Submit actual measured metrics for a service. Records created here are labeled LIVE TELEMETRY, separate from demonstration cycles.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={(e) => void handleIngestTelemetry(e)} className="grid gap-4 sm:grid-cols-3 lg:grid-cols-8 items-end">
            <div className="sm:col-span-2 space-y-1">
              <Label>Target Service</Label>
              <SelectNative value={ingestServiceId} onChange={(e) => setIngestServiceId(e.target.value)} required>
                {services.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </SelectNative>
            </div>
            <div className="space-y-1">
              <Label>CPU %</Label>
              <Input type="number" step="0.1" min="0" max="100" value={cpuInput} onChange={(e) => setCpuInput(e.target.value)} required />
            </div>
            <div className="space-y-1">
              <Label>Memory %</Label>
              <Input type="number" step="0.1" min="0" max="100" value={memInput} onChange={(e) => setMemInput(e.target.value)} required />
            </div>
            <div className="space-y-1">
              <Label>Network Mbps</Label>
              <Input type="number" step="0.1" min="0" value={netInput} onChange={(e) => setNetInput(e.target.value)} required />
            </div>
            <div className="space-y-1">
              <Label>Latency ms</Label>
              <Input type="number" step="1" min="0" value={respInput} onChange={(e) => setRespInput(e.target.value)} required />
            </div>
            <div className="space-y-1">
              <Label>Avail %</Label>
              <Input type="number" step="0.01" min="0" max="100" value={availInput} onChange={(e) => setAvailInput(e.target.value)} required />
            </div>
            <Button type="submit" disabled={submitting || services.length === 0}>
              Ingest Metric
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Logs & Events */}
      <Tabs defaultValue="logs">
        <TabsList>
          <TabsTrigger value="logs">Operational Logs ({logs.length})</TabsTrigger>
          <TabsTrigger value="events">System Events ({events.length})</TabsTrigger>
        </TabsList>

        <TabsContent value="logs">
          <Card>
            <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <CardTitle>Operational Log Stream</CardTitle>
                <CardDescription>Searchable application and monitoring logs</CardDescription>
              </div>
              <div className="flex items-center gap-2">
                <div className="relative">
                  <Search className="h-3.5 w-3.5 text-zinc-500 absolute left-2.5 top-2.5" />
                  <Input
                    className="pl-8 w-48"
                    placeholder="Search logs..."
                    value={logQuery}
                    onChange={(e) => setLogQuery(e.target.value)}
                  />
                </div>
                <SelectNative className="w-32" value={logLevel} onChange={(e) => setLogLevel(e.target.value)}>
                  <option value="">All Levels</option>
                  <option value="INFO">INFO</option>
                  <option value="WARN">WARN</option>
                  <option value="ERROR">ERROR</option>
                  <option value="CRITICAL">CRITICAL</option>
                </SelectNative>
              </div>
            </CardHeader>
            <CardContent className="p-0">
              {logs.length === 0 ? (
                <div className="p-6">
                  <EmptyState title="No matching logs" description="Adjust filters or run a monitoring cycle." />
                </div>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Time</TableHead>
                      <TableHead>Level</TableHead>
                      <TableHead>Source</TableHead>
                      <TableHead>Origin</TableHead>
                      <TableHead>Message</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {logs.map((log) => (
                      <TableRow key={log.id}>
                        <TableCell className="font-mono whitespace-nowrap">{formatShortTime(log.logged_at)}</TableCell>
                        <TableCell><StatusBadge value={log.level} /></TableCell>
                        <TableCell className="font-mono">{log.source}</TableCell>
                        <TableCell><DataSourceBadge source={log.data_source} /></TableCell>
                        <TableCell>{log.message}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="events">
          <Card>
            <CardContent className="p-0">
              {events.length === 0 ? (
                <div className="p-6">
                  <EmptyState title="No system events" description="System events appear as cycles and incidents occur." />
                </div>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Occurred</TableHead>
                      <TableHead>Event Type</TableHead>
                      <TableHead>Severity</TableHead>
                      <TableHead>Origin</TableHead>
                      <TableHead>Details</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {events.map((ev) => (
                      <TableRow key={ev.id}>
                        <TableCell className="font-mono whitespace-nowrap">{formatTimestamp(ev.occurred_at)}</TableCell>
                        <TableCell className="font-mono">{ev.event_type}</TableCell>
                        <TableCell><StatusBadge value={ev.severity} /></TableCell>
                        <TableCell><DataSourceBadge source={ev.data_source} /></TableCell>
                        <TableCell>
                          <p className="font-medium text-white">{ev.title}</p>
                          <p className="text-zinc-400">{ev.details}</p>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
