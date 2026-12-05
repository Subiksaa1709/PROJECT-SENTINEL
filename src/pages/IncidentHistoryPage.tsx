import { useCallback, useEffect, useState } from "react";
import { Search } from "lucide-react";
import { extractErrorMessage, sentinelApi } from "@/services/api";
import type { IncidentDetail, IncidentRecord } from "@/types/sentinel";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, SelectNative } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { DataSourceBadge, StatusBadge } from "@/components/common/StatusBadge";
import { formatTimestamp } from "@/lib/utils";

export function IncidentHistoryPage() {
  const [incidents, setIncidents] = useState<IncidentRecord[]>([]);
  const [detail, setDetail] = useState<IncidentDetail | null>(null);
  const [severity, setSeverity] = useState("");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    setError(null);
    try {
      const data = await sentinelApi.listIncidents({
        history_only: true,
        severity: severity || undefined,
        q: query || undefined,
      });
      setIncidents(data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [severity, query]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  const openDetail = async (id: string) => {
    setError(null);
    try {
      const res = await sentinelApi.getIncidentDetail(id);
      setDetail(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  if (loading) return <LoadingState label="Loading historical incident archive..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative">
          <Search className="h-3.5 w-3.5 text-zinc-500 absolute left-2.5 top-2.5" />
          <Input
            className="pl-8 w-64"
            placeholder="Search resolved/failed incidents..."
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
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadHistory()} />}

      {incidents.length === 0 ? (
        <EmptyState
          title="No historical incidents yet"
          description="Resolved and failed incidents appear here once remediation and verification complete."
        />
      ) : (
        <Card>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Code</TableHead>
                  <TableHead>Title</TableHead>
                  <TableHead>Service</TableHead>
                  <TableHead>Severity</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Verification</TableHead>
                  <TableHead>Origin</TableHead>
                  <TableHead>Resolved At</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {incidents.map((inc) => (
                  <TableRow
                    key={inc.id}
                    className="cursor-pointer"
                    onClick={() => void openDetail(inc.id)}
                  >
                    <TableCell className="font-mono text-white">{inc.incident_code}</TableCell>
                    <TableCell className="font-medium text-white">{inc.title}</TableCell>
                    <TableCell>{inc.service_name}</TableCell>
                    <TableCell><StatusBadge value={inc.severity} /></TableCell>
                    <TableCell><StatusBadge value={inc.status} /></TableCell>
                    <TableCell>
                      {inc.verification_outcome ? <StatusBadge value={inc.verification_outcome} /> : "—"}
                    </TableCell>
                    <TableCell><DataSourceBadge source={inc.data_source} /></TableCell>
                    <TableCell className="font-mono whitespace-nowrap">
                      {formatTimestamp(inc.resolved_at || inc.updated_at)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}

      {detail && (
        <Card>
          <CardHeader>
            <CardTitle>
              Audit Trail: {detail.incident_code} — {detail.title}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {detail.timeline.map((t) => (
              <div key={t.id} className="rounded border border-zinc-900 bg-black p-3 text-xs">
                <div className="flex items-center justify-between font-mono text-[11px] text-zinc-400">
                  <span>{t.event_type} · {t.actor}</span>
                  <span>{formatTimestamp(t.created_at)}</span>
                </div>
                <p className="mt-1 text-zinc-200">{t.note}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
