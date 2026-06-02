import { useState } from "react";
import { useParams, useLocation } from "wouter";
import { useGetAlert, useReviewAlert, getListAlertsQueryKey } from "@workspace/api-client-react";
import { useQueryClient } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import { Textarea } from "@/components/ui/textarea";
import { ArrowLeft, Shield, AlertTriangle, CheckCircle, XCircle, Clock } from "lucide-react";
import { formatDistanceToNow, format } from "date-fns";
import { useToast } from "@/hooks/use-toast";

function SeverityBadge({ severity }: { severity: string }) {
  const cls: Record<string, string> = {
    critical: "bg-red-500/15 text-red-400 border-red-500/30",
    high: "bg-orange-500/15 text-orange-400 border-orange-500/30",
    medium: "bg-yellow-500/15 text-yellow-400 border-yellow-500/30",
    low: "bg-green-500/15 text-green-400 border-green-500/30",
  };
  return (
    <span className={`inline-flex items-center px-2.5 py-1 rounded text-xs font-semibold border uppercase ${cls[severity] || cls.low}`}>
      {severity}
    </span>
  );
}

function JsonDisplay({ data }: { data: string | null | undefined }) {
  if (!data) return <p className="text-muted-foreground text-sm italic">No data available</p>;
  try {
    const parsed = JSON.parse(data);
    return (
      <pre className="text-xs font-mono bg-muted/30 p-3 rounded overflow-auto max-h-48 text-foreground/80">
        {JSON.stringify(parsed, null, 2)}
      </pre>
    );
  } catch {
    return (
      <pre className="text-xs font-mono bg-muted/30 p-3 rounded overflow-auto max-h-48 text-foreground/80">
        {data}
      </pre>
    );
  }
}

export default function Investigation() {
  const params = useParams<{ id: string }>();
  const [, setLocation] = useLocation();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const alertId = parseInt(params.id || "0");

  const { data: alert, isLoading, refetch } = useGetAlert(alertId);
  const reviewMutation = useReviewAlert();

  const [notes, setNotes] = useState("");
  const [reviewing, setReviewing] = useState(false);

  const handleReview = (status: "reviewed" | "closed") => {
    reviewMutation.mutate(
      { id: alertId, data: { status, notes } },
      {
        onSuccess: () => {
          toast({ title: `Alert marked as ${status}`, description: "Status updated successfully" });
          queryClient.invalidateQueries({ queryKey: getListAlertsQueryKey() });
          refetch();
          setReviewing(false);
        },
        onError: () => {
          toast({ title: "Update failed", variant: "destructive" });
        },
      }
    );
  };

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-64 w-full" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }

  if (!alert) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-muted-foreground">
        <AlertTriangle className="h-10 w-10 mb-3 opacity-30" />
        <p className="font-medium">Alert not found</p>
        <Button variant="outline" onClick={() => setLocation("/alerts")} className="mt-4">
          <ArrowLeft className="h-4 w-4 mr-2" /> Back to Alerts
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Button variant="outline" size="sm" onClick={() => setLocation("/alerts")}>
          <ArrowLeft className="h-4 w-4 mr-1.5" />
          Alerts
        </Button>
        <div className="flex items-center gap-3">
          <SeverityBadge severity={alert.severity} />
          <h1 className="text-xl font-bold tracking-tight">{alert.title}</h1>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="xl:col-span-2 space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold flex items-center gap-2">
                <Shield className="h-4 w-4 text-primary" />
                Prediction Analysis
              </CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-3 gap-4">
              <div className="bg-muted/30 rounded-lg p-4 text-center">
                <p className="text-xs text-muted-foreground uppercase tracking-wider mb-2">Risk Score</p>
                <p className={`text-4xl font-bold tabular-nums ${
                  alert.riskScore >= 80 ? "text-red-400" :
                  alert.riskScore >= 60 ? "text-orange-400" :
                  alert.riskScore >= 40 ? "text-yellow-400" : "text-green-400"
                }`}>{alert.riskScore}</p>
                <p className="text-xs text-muted-foreground mt-1">out of 100</p>
              </div>
              <div className="bg-muted/30 rounded-lg p-4 text-center">
                <p className="text-xs text-muted-foreground uppercase tracking-wider mb-2">Confidence</p>
                <p className="text-4xl font-bold tabular-nums text-primary">
                  {alert.confidence != null ? `${Math.round(alert.confidence * 100)}%` : "—"}
                </p>
                <p className="text-xs text-muted-foreground mt-1">ML model</p>
              </div>
              <div className="bg-muted/30 rounded-lg p-4 text-center">
                <p className="text-xs text-muted-foreground uppercase tracking-wider mb-2">Classification</p>
                <p className={`text-lg font-bold mt-2 ${alert.riskScore >= 50 ? "text-red-400" : "text-green-400"}`}>
                  {alert.riskScore >= 50 ? "MALICIOUS" : "NORMAL"}
                </p>
                <p className="text-xs text-muted-foreground mt-1">{alert.eventTemplate || "Unknown"}</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold">Alert Description</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-foreground/80 leading-relaxed">
                {alert.description || "No description available."}
              </p>
              {alert.username && (
                <p className="text-xs text-muted-foreground mt-3">
                  Associated user: <span className="font-mono text-foreground/70">{alert.username}</span>
                </p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold">Raw Event</CardTitle>
            </CardHeader>
            <CardContent>
              <JsonDisplay data={alert.rawEvent} />
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold">Normalized Event</CardTitle>
            </CardHeader>
            <CardContent>
              <JsonDisplay data={alert.normalizedEvent} />
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold flex items-center gap-2">
                <Clock className="h-4 w-4 text-primary" />
                Timeline
              </CardTitle>
            </CardHeader>
            <CardContent>
              {(alert as any).timeline?.length ? (
                <div className="relative pl-4">
                  <div className="absolute left-0 top-2 bottom-0 w-px bg-border" />
                  {(alert as any).timeline.map((entry: any, i: number) => (
                    <div key={i} className="relative mb-4 last:mb-0">
                      <div className="absolute -left-[17px] top-1.5 w-2.5 h-2.5 rounded-full bg-primary border-2 border-background" />
                      <p className="text-xs text-muted-foreground">
                        {format(new Date(entry.timestamp), "MMM dd, HH:mm:ss")}
                      </p>
                      <p className="text-sm font-medium mt-0.5">{entry.action}</p>
                      {entry.details && <p className="text-xs text-muted-foreground mt-0.5">{entry.details}</p>}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">No timeline entries</p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold">Current Status</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center gap-2">
                <span className="text-sm text-muted-foreground">Status:</span>
                <span className={`text-sm font-medium ${
                  alert.status === "open" ? "text-blue-400" :
                  alert.status === "reviewed" ? "text-purple-400" : "text-muted-foreground"
                }`}>{alert.status}</span>
              </div>
              <div className="text-xs text-muted-foreground">
                Created {formatDistanceToNow(new Date(alert.createdAt), { addSuffix: true })}
              </div>
              {alert.reviewedAt && (
                <div className="text-xs text-muted-foreground">
                  Reviewed {formatDistanceToNow(new Date(alert.reviewedAt), { addSuffix: true })}
                </div>
              )}

              {alert.status === "open" && (
                <>
                  {reviewing ? (
                    <div className="space-y-3">
                      <Textarea
                        placeholder="Add investigation notes (optional)..."
                        value={notes}
                        onChange={(e) => setNotes(e.target.value)}
                        className="text-sm h-24"
                      />
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          className="flex-1 border-purple-500/30 text-purple-400 hover:bg-purple-500/10"
                          onClick={() => handleReview("reviewed")}
                          disabled={reviewMutation.isPending}
                        >
                          <CheckCircle className="h-3.5 w-3.5 mr-1.5" />
                          Mark Reviewed
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          className="flex-1 border-muted text-muted-foreground hover:bg-muted/20"
                          onClick={() => handleReview("closed")}
                          disabled={reviewMutation.isPending}
                        >
                          <XCircle className="h-3.5 w-3.5 mr-1.5" />
                          Close
                        </Button>
                      </div>
                      <Button size="sm" variant="ghost" className="w-full text-xs" onClick={() => setReviewing(false)}>
                        Cancel
                      </Button>
                    </div>
                  ) : (
                    <Button
                      className="w-full"
                      variant="outline"
                      size="sm"
                      onClick={() => setReviewing(true)}
                    >
                      Review Alert
                    </Button>
                  )}
                </>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
