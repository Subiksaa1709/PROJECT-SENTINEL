import { AlertTriangle, Inbox, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/primitives";

export function LoadingState({ label = "Loading operational telemetry..." }: { label?: string }) {
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 text-xs font-mono text-zinc-400">
        <RefreshCw className="h-3.5 w-3.5 animate-spin" />
        <span>{label}</span>
      </div>
      <div className="grid gap-4 md:grid-cols-4">
        <Skeleton className="h-24 w-full border border-zinc-900" />
        <Skeleton className="h-24 w-full border border-zinc-900" />
        <Skeleton className="h-24 w-full border border-zinc-900" />
        <Skeleton className="h-24 w-full border border-zinc-900" />
      </div>
      <Skeleton className="h-64 w-full border border-zinc-900" />
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <Card className="border-zinc-600 bg-zinc-950">
      <CardContent className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 py-5">
        <div className="flex items-start gap-3">
          <AlertTriangle className="h-5 w-5 text-white shrink-0 mt-0.5" />
          <div>
            <p className="text-sm font-semibold text-white">Request Error</p>
            <p className="text-xs text-zinc-300 mt-0.5">{message}</p>
          </div>
        </div>
        {onRetry && (
          <Button variant="outline" size="sm" onClick={onRetry}>
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <Card className="border-dashed border-zinc-800 bg-black">
      <CardContent className="flex flex-col items-center justify-center py-12 text-center">
        <div className="mb-3 rounded-full border border-zinc-800 p-3 text-zinc-400">
          <Inbox className="h-5 w-5" />
        </div>
        <p className="text-sm font-semibold text-white">{title}</p>
        <p className="mt-1 max-w-md text-xs text-zinc-400">{description}</p>
        {action && <div className="mt-4">{action}</div>}
      </CardContent>
    </Card>
  );
}
