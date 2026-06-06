import {
  getGetDashboardQueryKey,
  getGetRecentActivityQueryKey,
  getGetThreatTrendQueryKey,
  getGetUserRiskScoresQueryKey,
  useGetDashboard,
  useGetUserRiskScores,
  useGetRecentActivity,
  useGetThreatTrend,
} from "@workspace/api-client-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, PieChart, Pie, Cell, Legend
} from "recharts";
import { Shield, AlertTriangle, Activity, ShieldAlert, TrendingUp, Users } from "lucide-react";
import { formatDistanceToNow } from "date-fns";

const SEVERITY_COLORS = {
  critical: "hsl(0 72% 51%)",
  high: "hsl(25 95% 53%)",
  medium: "hsl(48 96% 53%)",
  low: "hsl(142 76% 36%)",
};

function StatCard({ title, value, icon: Icon, desc, accent }: {
  title: string; value: number | string; icon: React.ElementType;
  desc?: string; accent?: string;
}) {
  return (
    <Card className="relative overflow-hidden">
      <div className={`absolute top-0 left-0 w-1 h-full ${accent || "bg-primary"}`} />
      <CardContent className="pt-5 pb-4 pl-5">
        <div className="flex items-start justify-between">
          <div>
            <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider">{title}</p>
            <p className="text-3xl font-bold mt-1 tabular-nums">{value}</p>
            {desc && <p className="text-xs text-muted-foreground mt-1">{desc}</p>}
          </div>
          <div className="p-2.5 rounded-lg bg-muted/30">
            <Icon className="h-5 w-5 text-muted-foreground" />
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

function SeverityBadge({ severity }: { severity: string }) {
  const variants: Record<string, string> = {
    critical: "bg-red-500/15 text-red-400 border-red-500/30",
    high: "bg-orange-500/15 text-orange-400 border-orange-500/30",
    medium: "bg-yellow-500/15 text-yellow-400 border-yellow-500/30",
    low: "bg-green-500/15 text-green-400 border-green-500/30",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${variants[severity] || variants.low}`}>
      {severity}
    </span>
  );
}

export default function Dashboard() {
  const { data: stats, isLoading: statsLoading } = useGetDashboard({
    query: {
      queryKey: getGetDashboardQueryKey(),
      refetchInterval: 30_000,
      refetchIntervalInBackground: true,
    },
  });
  const { data: riskScores, isLoading: riskLoading } = useGetUserRiskScores({
    query: {
      queryKey: getGetUserRiskScoresQueryKey(),
      refetchInterval: 30_000,
      refetchIntervalInBackground: true,
    },
  });
  const { data: activity, isLoading: activityLoading } = useGetRecentActivity({
    query: {
      queryKey: getGetRecentActivityQueryKey(),
      refetchInterval: 30_000,
      refetchIntervalInBackground: true,
    },
  });
  const { data: trend, isLoading: trendLoading } = useGetThreatTrend({
    query: {
      queryKey: getGetThreatTrendQueryKey(),
      refetchInterval: 30_000,
      refetchIntervalInBackground: true,
    },
  });

  const pieData = stats?.severityBreakdown
    ? Object.entries(stats.severityBreakdown)
        .filter(([, v]) => v > 0)
        .map(([k, v]) => ({ name: k, value: v, color: SEVERITY_COLORS[k as keyof typeof SEVERITY_COLORS] }))
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Threat Intelligence Dashboard</h1>
        <p className="text-muted-foreground text-sm mt-1">Real-time insider threat monitoring and analytics</p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {statsLoading ? (
          Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-28 rounded-xl" />)
        ) : (
          <>
            <StatCard title="Logs Processed" value={stats?.totalLogsProcessed ?? 0} icon={Activity} accent="bg-primary" />
            <StatCard title="Threats Detected" value={stats?.threatsDetected ?? 0} icon={ShieldAlert} accent="bg-red-500" />
            <StatCard title="High Risk Alerts" value={stats?.highRiskAlerts ?? 0} icon={AlertTriangle} accent="bg-orange-500" />
            <StatCard title="Open Alerts" value={stats?.openAlerts ?? 0} icon={Shield} accent="bg-yellow-500" />
          </>
        )}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <Card className="xl:col-span-2">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-semibold flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-primary" />
              Threat Detection Trend (14 Days)
            </CardTitle>
          </CardHeader>
          <CardContent>
            {trendLoading ? (
              <Skeleton className="h-48 w-full" />
            ) : (
              <ResponsiveContainer width="100%" height={200}>
                <LineChart data={trend || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                  <XAxis dataKey="date" tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }} />
                  <YAxis tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }} />
                  <Tooltip
                    contentStyle={{ background: "hsl(var(--card))", border: "1px solid hsl(var(--border))", borderRadius: 6 }}
                    labelStyle={{ color: "hsl(var(--foreground))", fontWeight: 600 }}
                  />
                  <Legend />
                  <Line type="monotone" dataKey="threats" stroke={SEVERITY_COLORS.critical} strokeWidth={2} dot={false} name="Threats" />
                  <Line type="monotone" dataKey="normal" stroke="hsl(var(--primary))" strokeWidth={2} dot={false} name="Normal" />
                </LineChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-semibold">Severity Breakdown</CardTitle>
          </CardHeader>
          <CardContent>
            {statsLoading ? (
              <Skeleton className="h-48 w-full" />
            ) : pieData.length > 0 ? (
              <ResponsiveContainer width="100%" height={200}>
                <PieChart>
                  <Pie data={pieData} cx="50%" cy="50%" innerRadius={50} outerRadius={80} dataKey="value">
                    {pieData.map((entry, index) => (
                      <Cell key={index} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ background: "hsl(var(--card))", border: "1px solid hsl(var(--border))", borderRadius: 6 }}
                  />
                  <Legend formatter={(v) => <span style={{ fontSize: 11 }}>{v}</span>} />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-48 flex items-center justify-center text-muted-foreground text-sm">
                No alert data yet
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-semibold flex items-center gap-2">
              <Users className="h-4 w-4 text-primary" />
              User Risk Rankings
            </CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            {riskLoading ? (
              <div className="p-4"><Skeleton className="h-32 w-full" /></div>
            ) : !riskScores?.length ? (
              <p className="text-muted-foreground text-sm p-4">No risk data yet. Upload logs to generate risk scores.</p>
            ) : (
              <div className="divide-y divide-border">
                {riskScores.slice(0, 8).map((u, i) => (
                  <div key={i} className="flex items-center justify-between px-4 py-2.5 hover:bg-muted/20 transition-colors">
                    <div className="flex items-center gap-3">
                      <span className="text-xs font-mono text-muted-foreground w-4">{i + 1}</span>
                      <span className="text-sm font-medium">{u.username || "Unknown"}</span>
                      <span className="text-xs text-muted-foreground">{u.threatCount} threats</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <div className="w-20 h-1.5 bg-muted rounded-full overflow-hidden">
                        <div
                          className="h-full rounded-full"
                          style={{
                            width: `${u.riskScore}%`,
                            background: u.riskScore >= 80 ? SEVERITY_COLORS.critical :
                              u.riskScore >= 60 ? SEVERITY_COLORS.high :
                              u.riskScore >= 40 ? SEVERITY_COLORS.medium : SEVERITY_COLORS.low
                          }}
                        />
                      </div>
                      <span className="text-sm font-bold tabular-nums w-8 text-right">{u.riskScore}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-semibold flex items-center gap-2">
              <Activity className="h-4 w-4 text-primary" />
              Recent Activity
            </CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            {activityLoading ? (
              <div className="p-4"><Skeleton className="h-32 w-full" /></div>
            ) : !activity?.length ? (
              <p className="text-muted-foreground text-sm p-4">No recent activity. Upload logs to begin monitoring.</p>
            ) : (
              <div className="divide-y divide-border max-h-72 overflow-y-auto">
                {activity.slice(0, 12).map((item) => (
                  <div key={item.id} className="flex items-start gap-3 px-4 py-2.5 hover:bg-muted/20 transition-colors">
                    <div className="mt-0.5">
                      {item.severity && <SeverityBadge severity={item.severity} />}
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm truncate">{item.message}</p>
                      <p className="text-xs text-muted-foreground mt-0.5">
                        {formatDistanceToNow(new Date(item.createdAt), { addSuffix: true })}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
