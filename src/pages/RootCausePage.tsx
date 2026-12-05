import { useCallback, useEffect, useMemo, useState } from "react";
import { CheckCircle2, Search } from "lucide-react";
import { Background, Controls, ReactFlow, type Edge, type Node } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { extractErrorMessage, sentinelApi } from "@/services/api";
import type { RootCauseRecord } from "@/types/sentinel";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input, SelectNative } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { StatusBadge } from "@/components/common/StatusBadge";
import { formatTimestamp } from "@/lib/utils";

export function RootCausePage() {
  const [records, setRecords] = useState<RootCauseRecord[]>([]);
  const [selected, setSelected] = useState<RootCauseRecord | null>(null);
  const [confidence, setConfidence] = useState("");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadRecords = useCallback(async () => {
    setError(null);
    try {
      const data = await sentinelApi.listRootCauses({
        confidence_level: confidence || undefined,
        q: query || undefined,
      });
      setRecords(data);
      setSelected((prev) => (prev ? data.find((r) => r.id === prev.id) || data[0] || null : data[0] || null));
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [confidence, query]);

  useEffect(() => {
    void loadRecords();
  }, [loadRecords]);

  const handleConfirm = async (id: string) => {
    setError(null);
    try {
      await sentinelApi.confirmRootCause(id);
      await loadRecords();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const { nodes, edges } = useMemo(() => {
    if (!selected) return { nodes: [] as Node[], edges: [] as Edge[] };
    const n: Node[] = [
      {
        id: "service",
        position: { x: 20, y: 80 },
        data: { label: `Service\n${selected.service_name || selected.service_id}` },
        style: { background: "#09090b", color: "#fff", border: "1px solid #52525b", fontSize: "11px", fontFamily: "monospace", whiteSpace: "pre-line" },
      },
      {
        id: "rca",
        position: { x: 260, y: 80 },
        data: { label: `${selected.detected_issue}\n[${selected.confidence_level}]` },
        style: { background: "#ffffff", color: "#000000", border: "1px solid #ffffff", fontSize: "11px", fontFamily: "monospace", whiteSpace: "pre-line" },
      },
      {
        id: "action",
        position: { x: 520, y: 80 },
        data: { label: `Recommended\n${selected.recommended_action}` },
        style: { background: "#09090b", color: "#fff", border: "1px dashed #a1a1aa", fontSize: "11px", fontFamily: "monospace", whiteSpace: "pre-line" },
      },
    ];
    const e: Edge[] = [
      { id: "s-r", source: "service", target: "rca", style: { stroke: "#ffffff" } },
      { id: "r-a", source: "rca", target: "action", style: { stroke: "#a1a1aa" } },
    ];
    return { nodes: n, edges: e };
  }, [selected]);

  if (loading) return <LoadingState label="Loading root cause analyses..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative">
          <Search className="h-3.5 w-3.5 text-zinc-500 absolute left-2.5 top-2.5" />
          <Input
            className="pl-8 w-64"
            placeholder="Search root causes..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <SelectNative className="w-44" value={confidence} onChange={(e) => setConfidence(e.target.value)}>
          <option value="">All Confidence</option>
          <option value="HIGH">HIGH</option>
          <option value="MEDIUM">MEDIUM</option>
          <option value="LOW">LOW</option>
        </SelectNative>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadRecords()} />}

      {records.length === 0 ? (
        <EmptyState
          title="No root cause analyses recorded"
          description="Root cause hypotheses are generated automatically when anomalies create incidents."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="lg:col-span-2 space-y-3">
            {records.map((rec) => (
              <Card
                key={rec.id}
                onClick={() => setSelected(rec)}
                className={`cursor-pointer transition-colors ${
                  selected?.id === rec.id ? "border-white" : "hover:border-zinc-600"
                }`}
              >
                <CardContent className="p-4 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-mono text-zinc-400">
                      {rec.incident_code || rec.incident_id}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <StatusBadge value={rec.confidence_level} />
                      {rec.is_confirmed && <Badge variant="solid">CONFIRMED</Badge>}
                    </div>
                  </div>
                  <p className="text-xs font-semibold text-white">{rec.detected_issue}</p>
                  <p className="text-[11px] text-zinc-400">{rec.service_name}</p>
                </CardContent>
              </Card>
            ))}
          </div>

          {selected && (
            <div className="lg:col-span-3 space-y-4">
              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <CardTitle>{selected.detected_issue}</CardTitle>
                      <CardDescription className="font-mono mt-1">
                        {selected.incident_code} · {selected.service_name} · Source: {selected.analysis_source}
                      </CardDescription>
                    </div>
                    {!selected.is_confirmed ? (
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={selected.supporting_evidence.length === 0}
                        onClick={() => void handleConfirm(selected.id)}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Confirm With Evidence
                      </Button>
                    ) : (
                      <Badge variant="solid">EVIDENCE CONFIRMED</Badge>
                    )}
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div>
                    <p className="text-[11px] font-mono uppercase text-zinc-500">Probable Root Cause (Hypothesis)</p>
                    <p className="mt-1 text-xs text-zinc-200 leading-relaxed">{selected.probable_root_cause}</p>
                  </div>

                  <div>
                    <p className="text-[11px] font-mono uppercase text-zinc-500">Confidence Rationale</p>
                    <p className="mt-1 text-xs text-zinc-300">{selected.confidence_rationale}</p>
                  </div>

                  <div className="h-52 w-full rounded border border-zinc-800 bg-black">
                    <ReactFlow nodes={nodes} edges={edges} fitView>
                      <Background color="#27272a" gap={16} />
                      <Controls />
                    </ReactFlow>
                  </div>

                  <div>
                    <p className="text-[11px] font-mono uppercase text-zinc-500 mb-2">
                      Supporting Telemetry Evidence ({selected.supporting_evidence.length})
                    </p>
                    {selected.supporting_evidence.length === 0 ? (
                      <p className="text-xs text-zinc-500">
                        No automated anomaly evidence attached yet; confirmation is blocked until evidence exists.
                      </p>
                    ) : (
                      <div className="space-y-2">
                        {selected.supporting_evidence.map((ev, idx) => (
                          <div key={idx} className="rounded border border-zinc-900 bg-black p-3 text-xs">
                            <div className="flex items-center justify-between font-mono">
                              <span className="text-white">{String(ev.metric_name || "metric")}</span>
                              <span className="text-zinc-400">
                                {String(ev.observed_value)} vs {String(ev.expected_threshold)}
                              </span>
                            </div>
                            <p className="mt-1 text-zinc-400">{String(ev.explanation || "")}</p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <p className="text-[11px] font-mono text-zinc-500">
                    Updated {formatTimestamp(selected.updated_at)}
                  </p>
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
