import React, { useCallback, useEffect, useState } from "react";
import { Brain, Search, Sparkles } from "lucide-react";
import { extractErrorMessage, sentinelApi } from "@/services/api";
import type { AIInsightRecord, AnomalyRecord, IncidentRecord, ServiceRecord } from "@/types/sentinel";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input, Label, SelectNative, Textarea } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { formatTimestamp } from "@/lib/utils";

const INSIGHT_TYPES = [
  "OPERATIONAL_SUMMARY",
  "ANOMALY_EXPLANATION",
  "INCIDENT_ANALYSIS",
  "ROOT_CAUSE_HYPOTHESIS",
  "PERFORMANCE_RECOMMENDATION",
  "RECOVERY_RECOMMENDATION",
];

export function AIInsightsPage() {
  const [insights, setInsights] = useState<AIInsightRecord[]>([]);
  const [services, setServices] = useState<ServiceRecord[]>([]);
  const [incidents, setIncidents] = useState<IncidentRecord[]>([]);
  const [anomalies, setAnomalies] = useState<AnomalyRecord[]>([]);

  const [filterType, setFilterType] = useState("");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Generator form
  const [insightType, setInsightType] = useState("OPERATIONAL_SUMMARY");
  const [serviceId, setServiceId] = useState("");
  const [incidentId, setIncidentId] = useState("");
  const [anomalyId, setAnomalyId] = useState("");
  const [customPrompt, setCustomPrompt] = useState("");
  const [generating, setGenerating] = useState(false);

  const loadData = useCallback(async () => {
    setError(null);
    try {
      const [insightList, svcList, incList, anoList] = await Promise.all([
        sentinelApi.listAiInsights({
          insight_type: filterType || undefined,
          q: query || undefined,
        }),
        sentinelApi.listServices(),
        sentinelApi.listIncidents(),
        sentinelApi.listAnomalies(),
      ]);
      setInsights(insightList);
      setServices(svcList);
      setIncidents(incList);
      setAnomalies(anoList);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [filterType, query]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    setError(null);
    try {
      await sentinelApi.generateAiInsight({
        insight_type: insightType,
        service_id: serviceId || undefined,
        incident_id: incidentId || undefined,
        anomaly_id: anomalyId || undefined,
        custom_prompt: customPrompt.trim() || undefined,
      });
      setCustomPrompt("");
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setGenerating(false);
    }
  };

  if (loading) return <LoadingState label="Loading AI insights..." />;

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-4 w-4" />
            Generate AI Operational Analysis
          </CardTitle>
          <CardDescription>
            Uses your configured LLM provider when an API key is set in Settings; otherwise produces clearly labeled Demonstration AI output.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={(e) => void handleGenerate(e)} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="space-y-1">
                <Label>Insight Type</Label>
                <SelectNative value={insightType} onChange={(e) => setInsightType(e.target.value)}>
                  {INSIGHT_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </SelectNative>
              </div>
              <div className="space-y-1">
                <Label>Target Service (Optional)</Label>
                <SelectNative value={serviceId} onChange={(e) => setServiceId(e.target.value)}>
                  <option value="">All Workspace Services</option>
                  {services.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </SelectNative>
              </div>
              <div className="space-y-1">
                <Label>Incident Context (Optional)</Label>
                <SelectNative value={incidentId} onChange={(e) => setIncidentId(e.target.value)}>
                  <option value="">None</option>
                  {incidents.map((i) => (
                    <option key={i.id} value={i.id}>
                      {i.incident_code} — {i.title}
                    </option>
                  ))}
                </SelectNative>
              </div>
              <div className="space-y-1">
                <Label>Anomaly Context (Optional)</Label>
                <SelectNative value={anomalyId} onChange={(e) => setAnomalyId(e.target.value)}>
                  <option value="">None</option>
                  {anomalies.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.metric_name}: {a.observed_value}
                    </option>
                  ))}
                </SelectNative>
              </div>
            </div>

            <div className="space-y-1">
              <Label>Additional Focus Prompt (Optional)</Label>
              <Textarea
                placeholder="E.g., Evaluate whether CPU saturation correlates with response latency spikes..."
                value={customPrompt}
                onChange={(e) => setCustomPrompt(e.target.value)}
              />
            </div>

            <Button type="submit" disabled={generating}>
              <Brain className="h-4 w-4" />
              {generating ? "Generating Insight..." : "Generate & Persist Insight"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center gap-3">
        <div className="relative">
          <Search className="h-3.5 w-3.5 text-zinc-500 absolute left-2.5 top-2.5" />
          <Input
            className="pl-8 w-64"
            placeholder="Search AI insights..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <SelectNative className="w-56" value={filterType} onChange={(e) => setFilterType(e.target.value)}>
          <option value="">All Insight Types</option>
          {INSIGHT_TYPES.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </SelectNative>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadData()} />}

      {insights.length === 0 ? (
        <EmptyState
          title="No AI insights found"
          description="Generate a new operational summary or incident analysis above."
        />
      ) : (
        <div className="space-y-4">
          {insights.map((item) => (
            <Card key={item.id}>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Badge variant="outline">{item.insight_type}</Badge>
                    <Badge variant={item.is_demonstration ? "subtle" : "solid"}>
                      {item.is_demonstration ? "DEMONSTRATION AI" : `LIVE LLM: ${item.provider.toUpperCase()}`}
                    </Badge>
                    <span className="text-[11px] font-mono text-zinc-500">{item.model_name}</span>
                  </div>
                  <span className="text-[11px] font-mono text-zinc-500">
                    {formatTimestamp(item.created_at)}
                  </span>
                </div>
                <CardTitle className="mt-2 text-base">{item.title}</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="text-xs text-zinc-200 leading-relaxed">{item.summary}</p>
                {item.recommendations.length > 0 && (
                  <div className="rounded border border-zinc-900 bg-black p-3 space-y-1.5">
                    <p className="text-[11px] font-mono uppercase text-zinc-400">Recommendations</p>
                    <ul className="list-disc pl-5 space-y-1 text-xs text-zinc-300">
                      {item.recommendations.map((rec, idx) => (
                        <li key={idx}>{rec}</li>
                      ))}
                    </ul>
                  </div>
                )}
                <p className="text-[11px] font-mono text-zinc-400 border-t border-zinc-900 pt-2">
                  Epistemic Note: {item.confidence_note}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
