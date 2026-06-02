import { useState } from "react";
import { useListEvents } from "@workspace/api-client-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Activity, ChevronLeft, ChevronRight } from "lucide-react";

const PAGE_SIZE = 50;

export default function Events() {
  const [page, setPage] = useState(0);
  const { data, isLoading } = useListEvents({ limit: PAGE_SIZE, offset: page * PAGE_SIZE });

  const totalPages = data ? Math.ceil(data.total / PAGE_SIZE) : 0;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Events Log</h1>
          <p className="text-muted-foreground text-sm mt-1">{data?.total ?? 0} total events processed</p>
        </div>
      </div>

      <Card>
        <CardContent className="p-0">
          {isLoading ? (
            <div className="p-4 space-y-2">
              {Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-10 w-full" />)}
            </div>
          ) : !data?.events?.length ? (
            <div className="flex flex-col items-center justify-center py-20 text-muted-foreground">
              <Activity className="h-10 w-10 mb-3 opacity-30" />
              <p className="font-medium">No events yet</p>
              <p className="text-sm mt-1">Upload log files to begin processing</p>
            </div>
          ) : (
            <>
              <div className="grid grid-cols-12 gap-2 px-4 py-2.5 text-xs font-medium text-muted-foreground uppercase tracking-wider bg-muted/20 border-b border-border">
                <span className="col-span-1">ID</span>
                <span className="col-span-2">Template</span>
                <span className="col-span-1">Level</span>
                <span className="col-span-1">Component</span>
                <span className="col-span-5">Content</span>
                <span className="col-span-1">Score</span>
                <span className="col-span-1">Label</span>
              </div>
              <div className="divide-y divide-border">
                {data.events.map((ev) => (
                  <div key={ev.id} className="grid grid-cols-12 gap-2 px-4 py-2.5 text-xs hover:bg-muted/10 transition-colors">
                    <span className="col-span-1 font-mono text-muted-foreground">{ev.id}</span>
                    <span className="col-span-2 text-foreground/80 truncate">{ev.eventTemplate || "—"}</span>
                    <span className={`col-span-1 font-medium ${
                      ev.level === "ERROR" ? "text-red-400" :
                      ev.level === "WARNING" ? "text-yellow-400" : "text-muted-foreground"
                    }`}>{ev.level || "—"}</span>
                    <span className="col-span-1 text-muted-foreground truncate">{ev.component || "—"}</span>
                    <span className="col-span-5 text-muted-foreground truncate font-mono">{ev.content || "—"}</span>
                    <span className={`col-span-1 font-bold tabular-nums ${
                      (ev.riskScore ?? 0) >= 80 ? "text-red-400" :
                      (ev.riskScore ?? 0) >= 60 ? "text-orange-400" :
                      (ev.riskScore ?? 0) >= 40 ? "text-yellow-400" : "text-green-400"
                    }`}>{ev.riskScore ?? "—"}</span>
                    <span className={`col-span-1 font-medium ${ev.prediction === 1 ? "text-red-400" : "text-green-400"}`}>
                      {ev.prediction === 1 ? "THREAT" : ev.prediction === 0 ? "NORMAL" : "—"}
                    </span>
                  </div>
                ))}
              </div>
              {totalPages > 1 && (
                <div className="flex items-center justify-between px-4 py-3 border-t border-border">
                  <span className="text-xs text-muted-foreground">
                    Page {page + 1} of {totalPages}
                  </span>
                  <div className="flex gap-2">
                    <Button size="sm" variant="outline" onClick={() => setPage(p => Math.max(0, p - 1))} disabled={page === 0}>
                      <ChevronLeft className="h-3.5 w-3.5" />
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => setPage(p => Math.min(totalPages - 1, p + 1))} disabled={page >= totalPages - 1}>
                      <ChevronRight className="h-3.5 w-3.5" />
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
