import React, { useCallback, useEffect, useRef, useState } from "react";
import { MessageSquarePlus, Plus, Search, Wrench } from "lucide-react";
import { extractErrorMessage, sentinelApi } from "@/services/api";
import type {
  IncidentDetail,
  IncidentRecord,
  RecoveryActionType,
  ServiceRecord,
} from "@/types/sentinel";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, SelectNative, Textarea } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/primitives";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { DataSourceBadge, StatusBadge } from "@/components/common/StatusBadge";
import { formatTimestamp } from "@/lib/utils";

export function IncidentsPage() {
  const [incidents, setIncidents] = useState<IncidentRecord[]>([]);
  const [services, setServices] = useState<ServiceRecord[]>([]);
  const [selectedDetail, setSelectedDetail] = useState<IncidentDetail | null>(null);
  const selectedIdRef = useRef<string | null>(null);

  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  // Create incident modal
  const [createOpen, setCreateOpen] = useState(false);
  const [newServiceId, setNewServiceId] = useState("");
  const [newTitle, setNewTitle] = useState("");
  const [newDescription, setNewDescription] = useState("");
  const [newSeverity, setNewSeverity] = useState("HIGH");
  const [newAction, setNewAction] = useState<RecoveryActionType>("RESTART_SERVICE");
  const [newRootCause, setNewRootCause] = useState("");

  // Timeline note & status form
  const [noteInput, setNoteInput] = useState("");
  const [nextStatus, setNextStatus] = useState("INVESTIGATING");

  const loadList = useCallback(async () => {
    setError(null);
    try {
      const [incList, svcList] = await Promise.all([
        sentinelApi.listIncidents({
          status: statusFilter || undefined,
          severity: severityFilter || undefined,
          q: query || undefined,
        }),
        sentinelApi.listServices(),
      ]);
      setIncidents(incList);
      setServices(svcList);
      if (svcList.length > 0) {
        setNewServiceId((prev) => prev || svcList[0].id);
      }
      if (incList.length > 0) {
        const currentId = selectedIdRef.current;
        const activeId =
          currentId && incList.some((i) => i.id === currentId)
            ? currentId
            : incList[0].id;
        const detail = await sentinelApi.getIncidentDetail(activeId);
        selectedIdRef.current = detail.id;
        setSelectedDetail(detail);
      } else {
        selectedIdRef.current = null;
        setSelectedDetail(null);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [statusFilter, severityFilter, query]);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  useEffect(() => {
    if (!selectedDetail) return;
    selectedIdRef.current = selectedDetail.id;
    const defaultNext: Record<string, string> = {
      OPEN: "INVESTIGATING",
      INVESTIGATING: "RECOVERING",
      RECOVERING: "INVESTIGATING",
      FAILED: "INVESTIGATING",
    };
    setNextStatus(defaultNext[selectedDetail.status] || "INVESTIGATING");
  }, [selectedDetail]);

  const selectIncident = async (id: string) => {
    setError(null);
    try {
      const detail = await sentinelApi.getIncidentDetail(id);
      selectedIdRef.current = detail.id;
      setSelectedDetail(detail);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBanner(null);
    try {
      const created = await sentinelApi.createIncident({
        service_id: newServiceId,
        title: newTitle,
        description: newDescription,
        severity: newSeverity,
        recommended_action: newAction,
        probable_root_cause: newRootCause || undefined,
      });
      setCreateOpen(false);
      setNewTitle("");
      setNewDescription("");
      setNewRootCause("");
      setBanner(`Opened incident ${created.incident_code}.`);
      await loadList();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleStatusChange = async () => {
    if (!selectedDetail) return;
    setError(null);
    setBanner(null);
    try {
      await sentinelApi.updateIncidentStatus(selectedDetail.id, { status: nextStatus });
      setBanner(`Incident ${selectedDetail.incident_code} updated to ${nextStatus}.`);
      await loadList();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDetail || !noteInput.trim()) return;
    setError(null);
    try {
      await sentinelApi.addIncidentNote(selectedDetail.id, noteInput);
      setNoteInput("");
      await selectIncident(selectedDetail.id);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleRequestRecovery = async () => {
    if (!selectedDetail) return;
    setError(null);
    setBanner(null);
    try {
      const rec = await sentinelApi.requestRecovery(selectedDetail.id, {
        action_type: selectedDetail.recommended_action,
        notes: `Requested from incident ${selectedDetail.incident_code}`,
      });
      setBanner(
        `Submitted simulated recovery request ${rec.action_code}. Approve and execute it in Recovery Center.`
      );
      await selectIncident(selectedDetail.id);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  if (loading) return <LoadingState label="Loading incidents..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="h-3.5 w-3.5 text-zinc-500 absolute left-2.5 top-2.5" />
            <Input
              className="pl-8 w-56"
              placeholder="Search incidents..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <SelectNative className="w-36" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Status</option>
            <option value="OPEN">OPEN</option>
            <option value="INVESTIGATING">INVESTIGATING</option>
            <option value="RECOVERING">RECOVERING</option>
            <option value="RESOLVED">RESOLVED</option>
            <option value="FAILED">FAILED</option>
          </SelectNative>
          <SelectNative className="w-36" value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)}>
            <option value="">All Severity</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </SelectNative>
        </div>

        <Dialog open={createOpen} onOpenChange={setCreateOpen}>
          <DialogTrigger asChild>
            <Button size="sm">
              <Plus className="h-3.5 w-3.5" />
              Create Incident
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Create Operational Incident</DialogTitle>
            </DialogHeader>
            <form onSubmit={(e) => void handleCreate(e)} className="space-y-3">
              <div className="space-y-1">
                <Label>Affected Service</Label>
                <SelectNative value={newServiceId} onChange={(e) => setNewServiceId(e.target.value)} required>
                  {services.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </SelectNative>
              </div>
              <div className="space-y-1">
                <Label>Title</Label>
                <Input required minLength={3} value={newTitle} onChange={(e) => setNewTitle(e.target.value)} />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <Label>Severity</Label>
                  <SelectNative value={newSeverity} onChange={(e) => setNewSeverity(e.target.value)}>
                    <option value="LOW">LOW</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="HIGH">HIGH</option>
                    <option value="CRITICAL">CRITICAL</option>
                  </SelectNative>
                </div>
                <div className="space-y-1">
                  <Label>Recommended Action</Label>
                  <SelectNative
                    value={newAction}
                    onChange={(e) => setNewAction(e.target.value as RecoveryActionType)}
                  >
                    <option value="RESTART_SERVICE">RESTART_SERVICE</option>
                    <option value="REDUCE_LOAD">REDUCE_LOAD</option>
                    <option value="RESTORE_SERVICE">RESTORE_SERVICE</option>
                  </SelectNative>
                </div>
              </div>
              <div className="space-y-1">
                <Label>Description</Label>
                <Textarea required minLength={5} value={newDescription} onChange={(e) => setNewDescription(e.target.value)} />
              </div>
              <div className="space-y-1">
                <Label>Initial Root Cause Hypothesis (Optional)</Label>
                <Input value={newRootCause} onChange={(e) => setNewRootCause(e.target.value)} />
              </div>
              <Button type="submit" className="w-full" disabled={services.length === 0}>
                Open Incident
              </Button>
            </form>
          </DialogContent>
        </Dialog>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadList()} />}
      {banner && (
        <div className="rounded border border-zinc-700 bg-zinc-950 p-3 text-xs font-mono text-white">
          {banner}
        </div>
      )}

      {incidents.length === 0 ? (
        <EmptyState
          title="No incidents found"
          description="Create an incident manually or run anomaly simulation in Monitoring."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="lg:col-span-2 space-y-3">
            {incidents.map((inc) => (
              <Card
                key={inc.id}
                onClick={() => void selectIncident(inc.id)}
                className={`cursor-pointer transition-colors ${
                  selectedDetail?.id === inc.id ? "border-white" : "hover:border-zinc-600"
                }`}
              >
                <CardContent className="p-4 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-mono text-zinc-400">{inc.incident_code}</span>
                    <div className="flex items-center gap-1.5">
                      <StatusBadge value={inc.severity} />
                      <StatusBadge value={inc.status} />
                    </div>
                  </div>
                  <p className="text-xs font-semibold text-white">{inc.title}</p>
                  <div className="flex items-center justify-between text-[11px] text-zinc-400">
                    <span>{inc.service_name}</span>
                    <span>x{inc.occurrence_count}</span>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>

          {selectedDetail && (
            <div className="lg:col-span-3 space-y-4">
              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-mono text-zinc-400">{selectedDetail.incident_code}</span>
                        <StatusBadge value={selectedDetail.severity} />
                        <StatusBadge value={selectedDetail.status} />
                        <DataSourceBadge source={selectedDetail.data_source} />
                      </div>
                      <CardTitle className="mt-2 text-base">{selectedDetail.title}</CardTitle>
                      <CardDescription className="mt-1">
                        Affected Service: {selectedDetail.service_name} · Recommended: {selectedDetail.recommended_action}
                      </CardDescription>
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-5">
                  <p className="text-xs text-zinc-200 leading-relaxed">{selectedDetail.description}</p>

                  {/* Status + Recovery controls */}
                  {selectedDetail.status !== "RESOLVED" && (
                    <div className="flex flex-wrap items-center gap-2 border-y border-zinc-900 py-3">
                      <SelectNative
                        className="w-40"
                        value={nextStatus}
                        onChange={(e) => setNextStatus(e.target.value)}
                      >
                        <option value="INVESTIGATING">INVESTIGATING</option>
                        <option value="RECOVERING">RECOVERING</option>
                        <option value="FAILED">FAILED</option>
                        <option value="RESOLVED">RESOLVED</option>
                      </SelectNative>
                      <Button variant="outline" size="sm" onClick={() => void handleStatusChange()}>
                        Update Status
                      </Button>
                      <Button variant="default" size="sm" onClick={() => void handleRequestRecovery()}>
                        <Wrench className="h-3.5 w-3.5" />
                        Request Simulated Recovery
                      </Button>
                    </div>
                  )}

                  {/* Investigation timeline */}
                  <div className="space-y-3">
                    <p className="text-[11px] font-mono uppercase text-zinc-400">Investigation Timeline</p>
                    <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                      {selectedDetail.timeline.map((entry) => (
                        <div key={entry.id} className="rounded border border-zinc-900 bg-black p-3 text-xs">
                          <div className="flex items-center justify-between font-mono text-[11px] text-zinc-400">
                            <span>{entry.event_type} · {entry.actor}</span>
                            <span>{formatTimestamp(entry.created_at)}</span>
                          </div>
                          <p className="mt-1 text-zinc-200">{entry.note}</p>
                        </div>
                      ))}
                    </div>

                    <form onSubmit={(e) => void handleAddNote(e)} className="flex gap-2">
                      <Input
                        placeholder="Add investigation timeline note..."
                        value={noteInput}
                        onChange={(e) => setNoteInput(e.target.value)}
                      />
                      <Button type="submit" variant="secondary" size="sm">
                        <MessageSquarePlus className="h-3.5 w-3.5" />
                        Add Note
                      </Button>
                    </form>
                  </div>
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
