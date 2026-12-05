import { useCallback, useEffect, useState } from "react";
import { Check, Search } from "lucide-react";
import { extractErrorMessage, sentinelApi } from "@/services/api";
import type { AnomalyRecord } from "@/types/sentinel";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input, SelectNative } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { DataSourceBadge, StatusBadge } from "@/components/common/StatusBadge";
import { formatTimestamp } from "@/lib/utils";

export function AnomaliesPage() {
  const [anomalies, setAnomalies] = useState<AnomalyRecord[]>([]);
  const [severity, setSeverity] = useState("");
  const [ackFilter, setAckFilter] = useState("");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnomalies = useCallback(async () => {
    setError(null);
    try {
      const data = await sentinelApi.listAnomalies({
        severity: severity || undefined,
        acknowledged: ackFilter === "" ? undefined : ackFilter === "true",
        q: query || undefined,
      });
      setAnomalies(data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [severity, ackFilter, query]);

  useEffect(() => {
    void loadAnomalies();
  }, [loadAnomalies]);

  const handleAcknowledge = async (id: string) => {
    setError(null);
    try {
      await sentinelApi.acknowledgeAnomaly(id);
      await loadAnomalies();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  if (loading) return <LoadingState label="Loading detected anomalies..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative">
          <Search className="h-3.5 w-3.5 text-zinc-500 absolute left-2.5 top-2.5" />
          <Input
            className="pl-8 w-64"
            placeholder="Search anomalies..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <SelectNative className="w-40" value={severity} onChange={(e) => setSeverity(e.target.value)}>
          <option value="">All Severities</option>
          <option value="CRITICAL">CRITICAL</option>
          <option value="HIGH">HIGH</option>
          <option value="MEDIUM">MEDIUM</option>
          <option value="LOW">LOW</option>
        </SelectNative>
        <SelectNative className="w-44" value={ackFilter} onChange={(e) => setAckFilter(e.target.value)}>
          <option value="">All States</option>
          <option value="false">Unacknowledged</option>
          <option value="true">Acknowledged</option>
        </SelectNative>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadAnomalies()} />}

      {anomalies.length === 0 ? (
        <EmptyState
          title="No anomalies detected"
          description="Run 'Simulate Anomaly' from Dashboard or Monitoring to observe statistical and threshold anomaly detection."
        />
      ) : (
        <Card>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Detected</TableHead>
                  <TableHead>Service</TableHead>
                  <TableHead>Metric</TableHead>
                  <TableHead>Observed / Expected</TableHead>
                  <TableHead>Severity</TableHead>
                  <TableHead>Origin</TableHead>
                  <TableHead>Explanation</TableHead>
                  <TableHead>Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {anomalies.map((ano) => (
                  <TableRow key={ano.id}>
                    <TableCell className="font-mono whitespace-nowrap">{formatTimestamp(ano.detected_at)}</TableCell>
                    <TableCell className="font-medium text-white">{ano.service_name || ano.service_id}</TableCell>
                    <TableCell className="font-mono">{ano.metric_name}</TableCell>
                    <TableCell className="font-mono">
                      {ano.observed_value} / {ano.expected_threshold}
                    </TableCell>
                    <TableCell><StatusBadge value={ano.severity} /></TableCell>
                    <TableCell><DataSourceBadge source={ano.data_source} /></TableCell>
                    <TableCell className="max-w-sm">{ano.explanation}</TableCell>
                    <TableCell>
                      {ano.is_acknowledged ? (
                        <span className="text-[11px] font-mono text-zinc-500">ACK</span>
                      ) : (
                        <Button size="sm" variant="outline" onClick={() => void handleAcknowledge(ano.id)}>
                          <Check className="h-3.5 w-3.5" />
                          Acknowledge
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
