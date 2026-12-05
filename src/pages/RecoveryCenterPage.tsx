import React, { useCallback, useEffect, useState } from "react";
import { Check, Play, ShieldCheck, X } from "lucide-react";
import { extractErrorMessage, sentinelApi } from "@/services/api";
import type {
  IncidentRecord,
  RecoveryActionRecord,
  RecoveryActionType,
  RecoveryHistoryRecord,
} from "@/types/sentinel";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input, Label, SelectNative } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { StatusBadge } from "@/components/common/StatusBadge";
import { formatTimestamp } from "@/lib/utils";

export function RecoveryCenterPage() {
  const [actions, setActions] = useState<RecoveryActionRecord[]>([]);
  const [history, setHistory] = useState<RecoveryHistoryRecord[]>([]);
  const [incidents, setIncidents] = useState<IncidentRecord[]>([]);

  const [incidentId, setIncidentId] = useState("");
  const [actionType, setActionType] = useState<RecoveryActionType>("RESTART_SERVICE");
  const [notes, setNotes] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setError(null);
    try {
      const [actList, histList, incList] = await Promise.all([
        sentinelApi.listRecoveryActions(),
        sentinelApi.listRecoveryHistory(),
        sentinelApi.listIncidents(),
      ]);
      setActions(actList);
      setHistory(histList);
      const activeIncs = incList.filter((i) => i.status !== "RESOLVED");
      setIncidents(activeIncs);
      if (activeIncs.length > 0) {
        setIncidentId((prev) => {
          if (prev && activeIncs.some((i) => i.id === prev)) return prev;
          setActionType(activeIncs[0].recommended_action);
          return activeIncs[0].id;
        });
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!incidentId) return;
    setError(null);
    setBanner(null);
    try {
      const rec = await sentinelApi.requestRecovery(incidentId, { action_type: actionType, notes });
      setNotes("");
      setBanner(`Submitted simulated recovery ${rec.action_code} (PENDING_APPROVAL).`);
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleApprove = async (id: string, approved: boolean) => {
    setError(null);
    setBanner(null);
    try {
      const rec = await sentinelApi.approveRecovery(id, {
        approved,
        comment: approved ? "Approved in Recovery Center" : "Rejected by operator",
      });
      setBanner(`Recovery ${rec.action_code} ${approved ? "APPROVED" : "REJECTED"}.`);
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleExecute = async (id: string) => {
    setError(null);
    setBanner(null);
    try {
      const rec = await sentinelApi.executeRecovery(id);
      setBanner(rec.result_summary);
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleVerify = async (id: string) => {
    setError(null);
    setBanner(null);
    try {
      const ver = await sentinelApi.verifyRecovery(id);
      setBanner(`Verification outcome: ${ver.outcome} — ${ver.summary}`);
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  if (loading) return <LoadingState label="Loading simulated recovery center..." />;

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-white/40 bg-zinc-950 p-4 flex items-center justify-between gap-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-wider text-white">
            SIMULATED RECOVERY WORKFLOW ONLY
          </p>
          <p className="text-xs text-zinc-400 mt-0.5">
            All recovery actions are strictly simulated on database state and require explicit approval before execution and verification. Never executes live host or infrastructure commands.
          </p>
        </div>
        <Badge variant="solid">SIMULATED</Badge>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Submit Simulated Recovery Request</CardTitle>
          <CardDescription>Create an approval-gated remediation request for an unresolved incident</CardDescription>
        </CardHeader>
        <CardContent>
          {incidents.length === 0 ? (
            <p className="text-xs text-zinc-400">
              No unresolved incidents currently require recovery. Trigger an anomaly or open an incident first.
            </p>
          ) : (
            <form onSubmit={(e) => void handleRequest(e)} className="grid gap-4 md:grid-cols-4 items-end">
              <div className="md:col-span-2 space-y-1">
                <Label>Unresolved Incident</Label>
                <SelectNative
                  value={incidentId}
                  onChange={(e) => {
                    const nextId = e.target.value;
                    setIncidentId(nextId);
                    const matched = incidents.find((i) => i.id === nextId);
                    if (matched) setActionType(matched.recommended_action);
                  }}
                  required
                >
                  {incidents.map((inc) => (
                    <option key={inc.id} value={inc.id}>
                      {inc.incident_code} — {inc.title} ({inc.status})
                    </option>
                  ))}
                </SelectNative>
              </div>
              <div className="space-y-1">
                <Label>Simulated Action</Label>
                <SelectNative
                  value={actionType}
                  onChange={(e) => setActionType(e.target.value as RecoveryActionType)}
                >
                  <option value="RESTART_SERVICE">RESTART_SERVICE</option>
                  <option value="REDUCE_LOAD">REDUCE_LOAD</option>
                  <option value="RESTORE_SERVICE">RESTORE_SERVICE</option>
                </SelectNative>
              </div>
              <Button type="submit">Request Approval</Button>
              <div className="md:col-span-4 space-y-1">
                <Label>Operator Notes (Optional)</Label>
                <Input
                  placeholder="Justification or pre-execution notes..."
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
              </div>
            </form>
          )}
        </CardContent>
      </Card>

      {error && <ErrorState message={error} onRetry={() => void loadData()} />}
      {banner && (
        <div className="rounded border border-zinc-700 bg-zinc-950 p-3 text-xs font-mono text-white">
          {banner}
        </div>
      )}

      {/* Recovery Actions Queue */}
      <Card>
        <CardHeader>
          <CardTitle>Recovery Action Queue ({actions.length})</CardTitle>
          <CardDescription>Approve, execute simulation, and verify post-recovery health</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {actions.length === 0 ? (
            <EmptyState
              title="No recovery actions requested"
              description="Submit a simulated recovery request above when an incident is active."
            />
          ) : (
            actions.map((act) => (
              <div
                key={act.id}
                className="rounded border border-zinc-800 bg-black p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
              >
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-mono text-zinc-400">{act.action_code}</span>
                    <Badge variant="subtle">SIMULATED</Badge>
                    <StatusBadge value={act.execution_status} />
                    <span className="text-xs font-mono text-zinc-400">
                      {act.incident_code} · {act.service_name}
                    </span>
                  </div>
                  <p className="text-sm font-semibold text-white">{act.title}</p>
                  <p className="text-xs text-zinc-300">{act.result_summary}</p>
                  <p className="text-[11px] font-mono text-zinc-500">
                    Requested by {act.requested_by} · {formatTimestamp(act.created_at)}
                    {act.approved_by ? ` · Decision by ${act.approved_by}` : ""}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  {act.approval_status === "PENDING_APPROVAL" && (
                    <>
                      <Button size="sm" onClick={() => void handleApprove(act.id, true)}>
                        <Check className="h-3.5 w-3.5" />
                        Approve
                      </Button>
                      <Button size="sm" variant="destructive" onClick={() => void handleApprove(act.id, false)}>
                        <X className="h-3.5 w-3.5" />
                        Reject
                      </Button>
                    </>
                  )}
                  {act.execution_status === "APPROVED" && (
                    <Button size="sm" onClick={() => void handleExecute(act.id)}>
                      <Play className="h-3.5 w-3.5" />
                      Execute Simulation
                    </Button>
                  )}
                  {(act.execution_status === "EXECUTED" || act.execution_status === "FAILED") && (
                    <Button size="sm" variant="outline" onClick={() => void handleVerify(act.id)}>
                      <ShieldCheck className="h-3.5 w-3.5" />
                      Verify Recovery
                    </Button>
                  )}
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {/* Immutable Recovery History */}
      <Card>
        <CardHeader>
          <CardTitle>Simulated Recovery Audit History</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          {history.length === 0 ? (
            <div className="p-6">
              <EmptyState title="No history recorded" description="Audit entries appear as recovery stages progress." />
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Timestamp</TableHead>
                  <TableHead>Stage</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Actor</TableHead>
                  <TableHead>Summary</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {history.map((h) => (
                  <TableRow key={h.id}>
                    <TableCell className="font-mono whitespace-nowrap">{formatTimestamp(h.recorded_at)}</TableCell>
                    <TableCell className="font-mono">{h.event_stage}</TableCell>
                    <TableCell><StatusBadge value={h.status_snapshot} /></TableCell>
                    <TableCell className="font-mono">{h.actor}</TableCell>
                    <TableCell>{h.summary}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
