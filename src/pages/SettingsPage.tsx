import React, { useCallback, useEffect, useState } from "react";
import { Save } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { extractErrorMessage, sentinelApi } from "@/services/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input, Label, SelectNative } from "@/components/ui/input";
import { ErrorState, LoadingState } from "@/components/common/StateViews";

export function SettingsPage() {
  const { refreshUser } = useAuth();
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState("");
  const [aiProvider, setAiProvider] = useState("demonstration");
  const [aiApiKey, setAiApiKey] = useState("");
  const [hasKey, setHasKey] = useState(false);
  const [aiModel, setAiModel] = useState("");
  const [aiBaseUrl, setAiBaseUrl] = useState("");

  const [cpuWarn, setCpuWarn] = useState("70");
  const [cpuCrit, setCpuCrit] = useState("95");
  const [memWarn, setMemWarn] = useState("75");
  const [memCrit, setMemCrit] = useState("95");
  const [respWarn, setRespWarn] = useState("300");
  const [respCrit, setRespCrit] = useState("1200");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedBanner, setSavedBanner] = useState<string | null>(null);

  const loadSettings = useCallback(async () => {
    setError(null);
    try {
      const profile = await sentinelApi.getSettings();
      setFullName(profile.full_name);
      setRole(profile.role);
      setAiProvider(profile.ai_provider || "demonstration");
      setHasKey(profile.has_ai_api_key);
      setAiModel(profile.ai_model || "");
      setAiBaseUrl(profile.ai_base_url || "");
      const prefs = profile.preferences_json || {};
      setCpuWarn(String(prefs.cpu_warning_threshold ?? 70));
      setCpuCrit(String(prefs.cpu_critical_threshold ?? 95));
      setMemWarn(String(prefs.memory_warning_threshold ?? 75));
      setMemCrit(String(prefs.memory_critical_threshold ?? 95));
      setRespWarn(String(prefs.response_warning_threshold ?? 300));
      setRespCrit(String(prefs.response_critical_threshold ?? 1200));
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSettings();
  }, [loadSettings]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSavedBanner(null);
    try {
      const updated = await sentinelApi.updateSettings({
        full_name: fullName,
        role,
        ai_provider: aiProvider,
        ai_api_key: aiApiKey.trim() || undefined,
        ai_model: aiModel.trim(),
        ai_base_url: aiBaseUrl.trim(),
        cpu_warning_threshold: Number(cpuWarn),
        cpu_critical_threshold: Number(cpuCrit),
        memory_warning_threshold: Number(memWarn),
        memory_critical_threshold: Number(memCrit),
        response_warning_threshold: Number(respWarn),
        response_critical_threshold: Number(respCrit),
      });
      setHasKey(updated.has_ai_api_key);
      setAiApiKey("");
      setSavedBanner("Settings saved to database.");
      await refreshUser();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleClearKey = async () => {
    setSaving(true);
    setError(null);
    try {
      const updated = await sentinelApi.updateSettings({
        clear_ai_api_key: true,
        ai_provider: "demonstration",
      });
      setHasKey(updated.has_ai_api_key);
      setAiProvider(updated.ai_provider);
      setSavedBanner("AI provider API key cleared; reverted to demonstration AI fallback.");
      await refreshUser();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingState label="Loading settings..." />;

  return (
    <form onSubmit={(e) => void handleSave(e)} className="space-y-6 max-w-3xl">
      {error && <ErrorState message={error} onRetry={() => void loadSettings()} />}
      {savedBanner && (
        <div className="rounded border border-zinc-700 bg-zinc-950 p-3 text-xs font-mono text-white">
          {savedBanner}
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Operator Profile</CardTitle>
          <CardDescription>Account identity for audit trails and recovery approvals</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1">
            <Label>Full Name</Label>
            <Input required value={fullName} onChange={(e) => setFullName(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label>Role</Label>
            <Input required value={role} onChange={(e) => setRole(e.target.value)} />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>AI Provider Configuration</CardTitle>
              <CardDescription>
                Configure an LLM provider API key or leave on demonstration mode. Keys are stored server-side and never returned in plaintext.
              </CardDescription>
            </div>
            <Badge variant={hasKey ? "solid" : "subtle"}>
              {hasKey ? "API KEY CONFIGURED" : "NO KEY (DEMO FALLBACK)"}
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1">
              <Label>AI Provider</Label>
              <SelectNative value={aiProvider} onChange={(e) => setAiProvider(e.target.value)}>
                <option value="demonstration">demonstration (Deterministic Fallback)</option>
                <option value="openai">openai</option>
                <option value="anthropic">anthropic</option>
                <option value="gemini">gemini</option>
                <option value="openai_compatible">openai_compatible</option>
              </SelectNative>
            </div>
            <div className="space-y-1">
              <Label>Model Name (Optional)</Label>
              <Input
                placeholder="e.g. gpt-4o-mini / gemini-2.0-flash"
                value={aiModel}
                onChange={(e) => setAiModel(e.target.value)}
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1">
              <Label>{hasKey ? "Replace API Key" : "API Key"}</Label>
              <Input
                type="password"
                placeholder={hasKey ? "•••••••• (leave blank to keep)" : "Paste provider API key"}
                value={aiApiKey}
                onChange={(e) => setAiApiKey(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label>Custom Base URL (Optional)</Label>
              <Input
                placeholder="https://api.openai.com/v1"
                value={aiBaseUrl}
                onChange={(e) => setAiBaseUrl(e.target.value)}
              />
            </div>
          </div>

          {hasKey && (
            <Button type="button" variant="destructive" size="sm" onClick={() => void handleClearKey()}>
              Clear Stored API Key
            </Button>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Anomaly Detection Thresholds</CardTitle>
          <CardDescription>Per-workspace alert thresholds used during monitoring and verification</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-3">
          <div className="space-y-1">
            <Label>CPU Warning %</Label>
            <Input type="number" value={cpuWarn} onChange={(e) => setCpuWarn(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label>CPU Critical %</Label>
            <Input type="number" value={cpuCrit} onChange={(e) => setCpuCrit(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label>Memory Warning %</Label>
            <Input type="number" value={memWarn} onChange={(e) => setMemWarn(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label>Memory Critical %</Label>
            <Input type="number" value={memCrit} onChange={(e) => setMemCrit(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label>Latency Warning (ms)</Label>
            <Input type="number" value={respWarn} onChange={(e) => setRespWarn(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label>Latency Critical (ms)</Label>
            <Input type="number" value={respCrit} onChange={(e) => setRespCrit(e.target.value)} />
          </div>
        </CardContent>
      </Card>

      <Button type="submit" disabled={saving}>
        <Save className="h-4 w-4" />
        {saving ? "Saving Settings..." : "Save Configuration"}
      </Button>
    </form>
  );
}
