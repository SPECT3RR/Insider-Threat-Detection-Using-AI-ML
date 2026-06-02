import { useState } from "react";
import { useGetMe } from "@workspace/api-client-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Settings, User, Shield, Database, KeyRound, Loader2, CheckCircle, XCircle } from "lucide-react";
import { useToast } from "@/hooks/use-toast";

export default function SettingsPage() {
  const { data: user, isLoading } = useGetMe();
  const { toast } = useToast();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [changingPw, setChangingPw] = useState(false);
  const [pwError, setPwError] = useState("");
  const [pwSuccess, setPwSuccess] = useState(false);

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwError("");
    setPwSuccess(false);

    if (newPassword.length < 8) {
      setPwError("New password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setPwError("Passwords do not match.");
      return;
    }

    setChangingPw(true);
    try {
      const token = localStorage.getItem("insider_guard_token");
      const resp = await fetch("/api/auth/change-password", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ currentPassword, newPassword }),
      });
      if (!resp.ok) {
        const data = await resp.json();
        throw new Error(data.detail || "Failed to change password");
      }
      setPwSuccess(true);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      toast({ title: "Password changed", description: "Your password has been updated successfully." });
    } catch (err: any) {
      setPwError(err.message);
    } finally {
      setChangingPw(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Settings</h1>
        <p className="text-muted-foreground text-sm mt-1">Platform configuration and account management</p>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        {/* Account Info */}
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-semibold flex items-center gap-2">
              <User className="h-4 w-4 text-primary" />
              Account Information
            </CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <div className="space-y-3">
                <Skeleton className="h-10 w-full" />
                <Skeleton className="h-10 w-full" />
              </div>
            ) : (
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
            )}
          </CardContent>
        </Card>

        {/* Change Password */}
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-semibold flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-primary" />
              Change Password
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleChangePassword} className="space-y-3">
              <div className="space-y-1.5">
                <Label htmlFor="current-password" className="text-xs">Current Password</Label>
                <Input
                  id="current-password"
                  type="password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  required
                  className="h-8 text-sm"
                  autoComplete="current-password"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="new-password" className="text-xs">New Password</Label>
                <Input
                  id="new-password"
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                  placeholder="Min. 8 characters"
                  className="h-8 text-sm"
                  autoComplete="new-password"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="confirm-password" className="text-xs">Confirm New Password</Label>
                <Input
                  id="confirm-password"
                  type="password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                  className="h-8 text-sm"
                  autoComplete="new-password"
                />
              </div>

              {pwError && (
                <div className="flex items-center gap-2 text-destructive text-xs bg-destructive/10 p-2 rounded border border-destructive/20">
                  <XCircle className="h-3.5 w-3.5 flex-shrink-0" />
                  {pwError}
                </div>
              )}
              {pwSuccess && (
                <div className="flex items-center gap-2 text-green-400 text-xs bg-green-500/10 p-2 rounded border border-green-500/20">
                  <CheckCircle className="h-3.5 w-3.5 flex-shrink-0" />
                  Password changed successfully.
                </div>
              )}

              <Button type="submit" size="sm" className="w-full" disabled={changingPw}>
                {changingPw && <Loader2 className="h-3.5 w-3.5 mr-1.5 animate-spin" />}
                Update Password
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Security Features */}
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-semibold flex items-center gap-2">
              <Shield className="h-4 w-4 text-primary" />
              Privacy &amp; Security
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5 text-sm">
            {[
              { label: "Username hashing", desc: "SHA-256 hashed before storage in event records" },
              { label: "AES-256 encryption", desc: "Log files encrypted at rest" },
              { label: "JWT authentication", desc: "All API requests require signed JWT tokens" },
              { label: "Argon2 passwords", desc: "Industry-standard key derivation function" },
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

        {/* Data Retention & ML */}
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-semibold flex items-center gap-2">
              <Database className="h-4 w-4 text-primary" />
              ML Model &amp; Data
            </CardTitle>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground space-y-2">
            <div className="grid grid-cols-2 gap-2">
              <div className="bg-muted/20 rounded p-2.5 border border-border">
                <p className="text-xs font-medium text-foreground">Algorithm</p>
                <p className="text-xs mt-0.5">XGBoost Classifier</p>
              </div>
              <div className="bg-muted/20 rounded p-2.5 border border-border">
                <p className="text-xs font-medium text-foreground">Features</p>
                <p className="text-xs mt-0.5">TF-IDF + Label Encoded</p>
              </div>
              <div className="bg-muted/20 rounded p-2.5 border border-border">
                <p className="text-xs font-medium text-foreground">Risk Scale</p>
                <p className="text-xs mt-0.5">0–100 (higher = riskier)</p>
              </div>
              <div className="bg-muted/20 rounded p-2.5 border border-border">
                <p className="text-xs font-medium text-foreground">Retention</p>
                <p className="text-xs mt-0.5">90 days default</p>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
