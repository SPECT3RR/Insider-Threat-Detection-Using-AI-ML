import { useState, useEffect, useCallback } from "react";
import { useLocation } from "wouter";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { AlertTriangle, ChevronRight, RefreshCw, ChevronLeft, ChevronRight as ChevronRightIcon } from "lucide-react";
import { formatDistanceToNow } from "date-fns";

interface Alert {
  id: number;
  title: string;
  description?: string;
  severity: string;
  status: string;
  riskScore: number;
  confidence?: number;
  username?: string;
  eventTemplate?: string;
  createdAt: string;
  reviewedAt?: string;
}

const PAGE_SIZE = 100;

function SeverityBadge({ severity }: { severity: string }) {
  const cls: Record<string, string> = {
    critical: "bg-red-500/15 text-red-400 border-red-500/30",
    high: "bg-orange-500/15 text-orange-400 border-orange-500/30",
    medium: "bg-yellow-500/15 text-yellow-400 border-yellow-500/30",
    low: "bg-green-500/15 text-green-400 border-green-500/30",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${cls[severity] || cls.low}`}>
      {severity.toUpperCase()}
    </span>
  );
}

function StatusBadge({ status }: { status: string }) {
  const cls: Record<string, string> = {
    open: "bg-blue-500/15 text-blue-400 border-blue-500/30",
    reviewed: "bg-purple-500/15 text-purple-400 border-purple-500/30",
    closed: "bg-muted text-muted-foreground border-border",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${cls[status] || cls.open}`}>
      {status}
    </span>
  );
}

export default function Alerts() {
  const [, setLocation] = useLocation();
  const [severityFilter, setSeverityFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [page, setPage] = useState(0);

  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(true);

  const fetchAlerts = useCallback(async () => {
    setIsLoading(true);
    const token = localStorage.getItem("insider_guard_token");
    const params = new URLSearchParams();
    if (severityFilter !== "all") params.set("severity", severityFilter);
    if (statusFilter !== "all") params.set("status", statusFilter);
    params.set("limit", String(PAGE_SIZE));
    params.set("offset", String(page * PAGE_SIZE));

    try {
      const resp = await fetch(`/api/alerts?${params}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!resp.ok) throw new Error("Failed to fetch");
      const data = await resp.json();
      setAlerts(data.alerts ?? []);
      setTotal(data.total ?? 0);
    } catch {
      setAlerts([]);
      setTotal(0);
    } finally {
      setIsLoading(false);
    }
  }, [severityFilter, statusFilter, page]);

  useEffect(() => {
    setPage(0);
  }, [severityFilter, statusFilter]);

  useEffect(() => {
    fetchAlerts();
  }, [fetchAlerts]);

  const totalPages = Math.ceil(total / PAGE_SIZE);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Alert Management</h1>
          <p className="text-muted-foreground text-sm mt-1">
            {total.toLocaleString()} alert{total !== 1 ? "s" : ""} found
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={fetchAlerts} disabled={isLoading}>
          <RefreshCw className={`h-3.5 w-3.5 mr-1.5 ${isLoading ? "animate-spin" : ""}`} />
          Refresh
        </Button>
      </div>

      <div className="flex gap-3">
        <Select value={severityFilter} onValueChange={setSeverityFilter}>
          <SelectTrigger className="w-44">
            <SelectValue placeholder="All Severities" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Severities</SelectItem>
            <SelectItem value="critical">Critical</SelectItem>
            <SelectItem value="high">High</SelectItem>
            <SelectItem value="medium">Medium</SelectItem>
            <SelectItem value="low">Low</SelectItem>
          </SelectContent>
        </Select>

        <Select value={statusFilter} onValueChange={setStatusFilter}>
          <SelectTrigger className="w-44">
            <SelectValue placeholder="All Statuses" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Statuses</SelectItem>
            <SelectItem value="open">Open</SelectItem>
            <SelectItem value="reviewed">Reviewed</SelectItem>
            <SelectItem value="closed">Closed</SelectItem>
          </SelectContent>
        </Select>
      </div>

      <Card>
        <CardContent className="p-0">
          {isLoading ? (
            <div className="p-4 space-y-2">
              {Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-12 w-full" />)}
            </div>
          ) : alerts.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-20 text-muted-foreground">
              <AlertTriangle className="h-10 w-10 mb-3 opacity-30" />
              <p className="font-medium">No alerts match these filters</p>
              <p className="text-sm mt-1">Try adjusting the severity or status filters</p>
            </div>
          ) : (
            <>
              <div className="grid grid-cols-12 gap-3 px-4 py-2.5 text-xs font-medium text-muted-foreground uppercase tracking-wider bg-muted/20 border-b border-border">
                <span className="col-span-1">Risk</span>
                <span className="col-span-4">Alert</span>
                <span className="col-span-2">Severity</span>
                <span className="col-span-2">Status</span>
                <span className="col-span-2">Template</span>
                <span className="col-span-1">Age</span>
              </div>
              <div className="divide-y divide-border">
                {alerts.map((alert) => (
                  <button
                    key={alert.id}
                    onClick={() => setLocation(`/investigation/${alert.id}`)}
                    className="grid grid-cols-12 gap-3 px-4 py-3 w-full text-left hover:bg-muted/20 transition-colors group"
                  >
                    <div className="col-span-1 flex items-center">
                      <span className={`text-sm font-bold tabular-nums ${
                        alert.riskScore >= 80 ? "text-red-400" :
                        alert.riskScore >= 60 ? "text-orange-400" :
                        alert.riskScore >= 40 ? "text-yellow-400" : "text-green-400"
                      }`}>{alert.riskScore}</span>
                    </div>
                    <div className="col-span-4 flex items-center">
                      <span className="text-sm font-medium truncate">{alert.title}</span>
                    </div>
                    <div className="col-span-2 flex items-center">
                      <SeverityBadge severity={alert.severity} />
                    </div>
                    <div className="col-span-2 flex items-center">
                      <StatusBadge status={alert.status} />
                    </div>
                    <div className="col-span-2 flex items-center">
                      <span className="text-xs text-muted-foreground truncate">{alert.eventTemplate || "—"}</span>
                    </div>
                    <div className="col-span-1 flex items-center justify-between">
                      <span className="text-xs text-muted-foreground">
                        {formatDistanceToNow(new Date(alert.createdAt), { addSuffix: false })}
                      </span>
                      <ChevronRight className="h-3.5 w-3.5 text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity" />
                    </div>
                  </button>
                ))}
              </div>

              {totalPages > 1 && (
                <div className="flex items-center justify-between px-4 py-3 border-t border-border">
                  <span className="text-xs text-muted-foreground">
                    Page {page + 1} of {totalPages} · {total.toLocaleString()} total
                  </span>
                  <div className="flex gap-2">
                    <Button size="sm" variant="outline" onClick={() => setPage(p => Math.max(0, p - 1))} disabled={page === 0}>
                      <ChevronLeft className="h-3.5 w-3.5" />
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => setPage(p => Math.min(totalPages - 1, p + 1))} disabled={page >= totalPages - 1}>
                      <ChevronRightIcon className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>
              )}
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
