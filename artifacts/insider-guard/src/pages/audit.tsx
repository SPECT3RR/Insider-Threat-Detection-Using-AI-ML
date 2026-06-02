import { useListAuditLogs } from "@workspace/api-client-react";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { FileText } from "lucide-react";
import { format } from "date-fns";

export default function AuditLog() {
  const { data, isLoading } = useListAuditLogs({ limit: 200, offset: 0 });

  const actionColor: Record<string, string> = {
    LOGIN_SUCCESS: "text-green-400",
    LOGIN_FAILED: "text-red-400",
    USER_REGISTERED: "text-blue-400",
    FILE_UPLOADED: "text-primary",
    ALERT_REVIEWED: "text-purple-400",
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Audit Trail</h1>
        <p className="text-muted-foreground text-sm mt-1">
          Complete record of all system activity — {data?.total ?? 0} entries
        </p>
      </div>

      <Card>
        <CardContent className="p-0">
          {isLoading ? (
            <div className="p-4 space-y-2">
              {Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-10 w-full" />)}
            </div>
          ) : !data?.logs?.length ? (
            <div className="flex flex-col items-center justify-center py-20 text-muted-foreground">
              <FileText className="h-10 w-10 mb-3 opacity-30" />
              <p className="font-medium">No audit entries yet</p>
              <p className="text-sm mt-1">System events will appear here</p>
            </div>
          ) : (
            <>
              <div className="grid grid-cols-12 gap-3 px-4 py-2.5 text-xs font-medium text-muted-foreground uppercase tracking-wider bg-muted/20 border-b border-border">
                <span className="col-span-2">Action</span>
                <span className="col-span-2">User</span>
                <span className="col-span-5">Details</span>
                <span className="col-span-2">IP Address</span>
                <span className="col-span-1">Time</span>
              </div>
              <div className="divide-y divide-border max-h-[600px] overflow-y-auto">
                {data.logs.map((log) => (
                  <div key={log.id} className="grid grid-cols-12 gap-3 px-4 py-2.5 hover:bg-muted/10 transition-colors text-xs">
                    <span className={`col-span-2 font-semibold font-mono ${actionColor[log.action] || "text-foreground"}`}>
                      {log.action}
                    </span>
                    <span className="col-span-2 text-muted-foreground">{log.username || "system"}</span>
                    <span className="col-span-5 text-muted-foreground truncate">{log.details || "—"}</span>
                    <span className="col-span-2 font-mono text-muted-foreground">{log.ipAddress || "—"}</span>
                    <span className="col-span-1 text-muted-foreground tabular-nums">
                      {log.createdAt ? format(new Date(log.createdAt), "HH:mm:ss") : "—"}
                    </span>
                  </div>
                ))}
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
