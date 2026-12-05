import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Plus, Search, Trash2 } from "lucide-react";
import { Background, Controls, ReactFlow, type Edge, type Node } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { extractErrorMessage, sentinelApi } from "@/services/api";
import type { ServiceRecord } from "@/types/sentinel";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, SelectNative, Textarea } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/primitives";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { DataSourceBadge, StatusBadge } from "@/components/common/StatusBadge";
import { formatTimestamp } from "@/lib/utils";

export function ServicesPage() {
  const [services, setServices] = useState<ServiceRecord[]>([]);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);

  // Create form
  const [serviceKey, setServiceKey] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [environment, setEnvironment] = useState("production");
  const [tier, setTier] = useState("core");
  const [endpointUrl, setEndpointUrl] = useState("");
  const [dataSource, setDataSource] = useState<"DEMONSTRATION" | "REAL_TELEMETRY">("REAL_TELEMETRY");
  const [creating, setCreating] = useState(false);

  const loadServices = useCallback(async () => {
    setError(null);
    try {
      const data = await sentinelApi.listServices({
        q: query || undefined,
        status: statusFilter || undefined,
      });
      setServices(data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [query, statusFilter]);

  useEffect(() => {
    void loadServices();
  }, [loadServices]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    setError(null);
    try {
      await sentinelApi.createService({
        service_key: serviceKey.trim(),
        name: name.trim(),
        description: description.trim(),
        environment,
        tier,
        endpoint_url: endpointUrl.trim() || undefined,
        data_source: dataSource,
      });
      setDialogOpen(false);
      setServiceKey("");
      setName("");
      setDescription("");
      setEndpointUrl("");
      await loadServices();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setCreating(false);
    }
  };

  const handleDelete = async (id: string) => {
    setError(null);
    try {
      await sentinelApi.deleteService(id);
      await loadServices();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const { nodes, edges } = useMemo(() => {
    const flowNodes: Node[] = services.map((svc, idx) => ({
      id: svc.service_key,
      position: { x: (idx % 3) * 260 + 20, y: Math.floor(idx / 3) * 140 + 20 },
      data: {
        label: `${svc.name}\n[${svc.status}] CPU ${svc.cpu_usage}%`,
      },
      style: {
        background: svc.status === "CRITICAL" || svc.status === "DOWN" ? "#ffffff" : "#09090b",
        color: svc.status === "CRITICAL" || svc.status === "DOWN" ? "#000000" : "#ffffff",
        border: "1px solid #ffffff",
        borderRadius: "6px",
        fontSize: "11px",
        fontFamily: "monospace",
        padding: "10px",
        width: 210,
        whiteSpace: "pre-line",
      },
    }));

    const keySet = new Set(services.map((s) => s.service_key));
    const flowEdges: Edge[] = [];
    for (const svc of services) {
      for (const dep of svc.dependencies_json || []) {
        if (keySet.has(dep)) {
          flowEdges.push({
            id: `${svc.service_key}->${dep}`,
            source: svc.service_key,
            target: dep,
            animated: svc.status !== "HEALTHY",
            style: { stroke: "#a1a1aa", strokeWidth: 1.5 },
          });
        }
      }
    }
    return { nodes: flowNodes, edges: flowEdges };
  }, [services]);

  if (loading) return <LoadingState label="Loading services catalog..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="h-3.5 w-3.5 text-zinc-500 absolute left-2.5 top-2.5" />
            <Input
              className="pl-8 w-64"
              placeholder="Search services..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <SelectNative className="w-40" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="HEALTHY">HEALTHY</option>
            <option value="WARNING">WARNING</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="DOWN">DOWN</option>
          </SelectNative>
        </div>

        <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
          <DialogTrigger asChild>
            <Button size="sm">
              <Plus className="h-3.5 w-3.5" />
              Register Service
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Register Service</DialogTitle>
            </DialogHeader>
            <form onSubmit={(e) => void handleCreate(e)} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <Label>Service Key</Label>
                  <Input
                    required
                    placeholder="svc-payments-api"
                    value={serviceKey}
                    onChange={(e) => setServiceKey(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label>Display Name</Label>
                  <Input
                    required
                    placeholder="Payments API"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                  />
                </div>
              </div>
              <div className="grid grid-cols-3 gap-3">
                <div className="space-y-1">
                  <Label>Environment</Label>
                  <Input value={environment} onChange={(e) => setEnvironment(e.target.value)} />
                </div>
                <div className="space-y-1">
                  <Label>Tier</Label>
                  <Input value={tier} onChange={(e) => setTier(e.target.value)} />
                </div>
                <div className="space-y-1">
                  <Label>Data Source</Label>
                  <SelectNative
                    value={dataSource}
                    onChange={(e) => setDataSource(e.target.value as "DEMONSTRATION" | "REAL_TELEMETRY")}
                  >
                    <option value="REAL_TELEMETRY">REAL_TELEMETRY</option>
                    <option value="DEMONSTRATION">DEMONSTRATION</option>
                  </SelectNative>
                </div>
              </div>
              <div className="space-y-1">
                <Label>Endpoint URL (Optional)</Label>
                <Input
                  placeholder="https://api.internal/health"
                  value={endpointUrl}
                  onChange={(e) => setEndpointUrl(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label>Description</Label>
                <Textarea value={description} onChange={(e) => setDescription(e.target.value)} />
              </div>
              <Button type="submit" className="w-full" disabled={creating}>
                {creating ? "Registering..." : "Create Service"}
              </Button>
            </form>
          </DialogContent>
        </Dialog>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadServices()} />}

      {/* Service Topology Map */}
      {services.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Service Dependency Topology</CardTitle>
            <CardDescription>Interactive React Flow map of user-isolated services and declared dependencies</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-72 w-full rounded border border-zinc-800 bg-black">
              <ReactFlow nodes={nodes} edges={edges} fitView>
                <Background color="#27272a" gap={18} />
                <Controls />
              </ReactFlow>
            </div>
          </CardContent>
        </Card>
      )}

      {services.length === 0 ? (
        <EmptyState
          title="No services match your filter"
          description="Register a service or clear the search filter."
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {services.map((svc) => (
            <Card key={svc.id}>
              <CardHeader className="flex flex-row items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <CardTitle>{svc.name}</CardTitle>
                    <StatusBadge value={svc.status} />
                  </div>
                  <CardDescription className="font-mono mt-1">
                    {svc.service_key} · {svc.environment} · {svc.tier}
                  </CardDescription>
                </div>
                <div className="flex items-center gap-2">
                  <DataSourceBadge source={svc.data_source} />
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={`Delete ${svc.name}`}
                    onClick={() => void handleDelete(svc.id)}
                  >
                    <Trash2 className="h-4 w-4 text-zinc-400 hover:text-white" />
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="space-y-3">
                <p className="text-xs text-zinc-300">{svc.description || "No description provided."}</p>
                <div className="grid grid-cols-4 gap-2 rounded border border-zinc-900 bg-black p-3 font-mono text-xs">
                  <div>
                    <p className="text-[10px] text-zinc-500">CPU</p>
                    <p>{svc.cpu_usage}%</p>
                  </div>
                  <div>
                    <p className="text-[10px] text-zinc-500">MEM</p>
                    <p>{svc.memory_usage}%</p>
                  </div>
                  <div>
                    <p className="text-[10px] text-zinc-500">LATENCY</p>
                    <p>{svc.response_time_ms}ms</p>
                  </div>
                  <div>
                    <p className="text-[10px] text-zinc-500">AVAIL</p>
                    <p>{svc.availability_pct}%</p>
                  </div>
                </div>
                <p className="text-[11px] font-mono text-zinc-500">
                  Last checked: {formatTimestamp(svc.last_checked_at)}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
