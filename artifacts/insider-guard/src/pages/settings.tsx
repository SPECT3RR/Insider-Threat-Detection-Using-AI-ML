import { useGetMe } from "@workspace/api-client-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Settings, User, Shield, Database, Bell } from "lucide-react";

export default function SettingsPage() {
  const { data: user, isLoading } = useGetMe();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Settings</h1>
        <p className="text-muted-foreground text-sm mt-1">Platform configuration and account management</p>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-semibold flex items-center gap-2">
              <User className="h-4 w-4 text-primary" />
              Account Information
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {isLoading ? (
              <div className="space-y-3">
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
              </div>
            ) : (
              <>
                <div className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
                  <div>
                    <p className="text-xs text-muted-foreground uppercase tracking-wider mb-1">Username</p>
                    <p className="font-medium">{user?.username}</p>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground uppercase tracking-wider mb-1">Email</p>
                    <p className="font-medium">{user?.email}</p>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground uppercase tracking-wider mb-1">Role</p>
                    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${
                      user?.role === "admin"
                        ? "bg-purple-500/15 text-purple-400 border-purple-500/30"
                        : "bg-blue-500/15 text-blue-400 border-blue-500/30"
                    }`}>
                      {user?.role === "admin" ? "Administrator" : "Analyst"}
                    </span>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground uppercase tracking-wider mb-1">Member Since</p>
                    <p className="font-medium text-muted-foreground">
                      {user?.createdAt ? new Date(user.createdAt).toLocaleDateString() : "—"}
                    </p>
                  </div>
                </div>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-semibold flex items-center gap-2">
              <Shield className="h-4 w-4 text-primary" />
              Privacy & Security
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {[
              { label: "Username hashing", desc: "Usernames are SHA-256 hashed before storage in event records" },
              { label: "AES-256 encryption", desc: "Log files are encrypted at rest using AES-256-CBC" },
              { label: "JWT authentication", desc: "All API requests require signed JWT tokens" },
              { label: "Argon2 passwords", desc: "Passwords hashed with Argon2 — industry-standard KDF" },
            ].map((item) => (
              <div key={item.label} className="flex gap-3 p-2.5 bg-muted/20 rounded-lg border border-border">
                <div className="w-2 h-2 rounded-full bg-green-400 mt-1.5 flex-shrink-0" />
                <div>
                  <p className="font-medium text-xs">{item.label}</p>
                  <p className="text-xs text-muted-foreground mt-0.5">{item.desc}</p>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-semibold flex items-center gap-2">
              <Database className="h-4 w-4 text-primary" />
              Data Retention
            </CardTitle>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground space-y-2">
            <p>Default retention: <span className="text-foreground font-medium">90 days</span></p>
            <p>Events older than the retention period are automatically purged.</p>
            <p className="text-xs italic mt-2">Custom retention policies available in the Admin panel.</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-semibold flex items-center gap-2">
              <Bell className="h-4 w-4 text-primary" />
              ML Model Information
            </CardTitle>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground space-y-2">
            <p>Algorithm: <span className="text-foreground font-medium">XGBoost Classifier</span></p>
            <p>Features: <span className="text-foreground font-medium">TF-IDF + Label Encoded Fields</span></p>
            <p>Input schema: Month, Date, Level, Component, PID, EventTemplate, Content</p>
            <p className="text-xs italic mt-2">Model loaded from pre-trained .pkl file at startup.</p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
