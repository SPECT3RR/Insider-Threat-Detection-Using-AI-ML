import { useState, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { getGetDashboardQueryKey, getListAlertsQueryKey, getListEventsQueryKey } from "@workspace/api-client-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Upload, FileText, CheckCircle, AlertCircle, X, Info, Trash2, Loader2 } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";

export default function UploadLogs() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [result, setResult] = useState<{
    message: string;
    eventsProcessed: number;
    threatsDetected: number;
    alertsGenerated: number;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [clearing, setClearing] = useState(false);

  const handleClearAllData = async () => {
    setClearing(true);
    try {
      const token = localStorage.getItem("insider_guard_token");
      const resp = await fetch("/api/logs/all", {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!resp.ok) {
        const data = await resp.json();
        throw new Error(data.detail || "Failed to clear data");
      }
      const data = await resp.json();
      queryClient.invalidateQueries({ queryKey: getGetDashboardQueryKey() });
      queryClient.invalidateQueries({ queryKey: getListAlertsQueryKey() });
      queryClient.invalidateQueries({ queryKey: getListEventsQueryKey() });
      setResult(null);
      setSelectedFile(null);
      toast({ title: "Data cleared", description: data.message });
    } catch (err: any) {
      toast({ title: "Clear failed", description: err.message, variant: "destructive" });
    } finally {
      setClearing(false);
    }
  };

  const handleFile = (file: File) => {
    const name = file.name.toLowerCase();
    if (!name.endsWith(".csv") && !name.endsWith(".json") && !name.endsWith(".evtx")) {
      toast({ title: "Invalid file type", description: "Please upload CSV, JSON, or EVTX files", variant: "destructive" });
      return;
    }
    setSelectedFile(file);
    setResult(null);
    setError(null);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  };

  const handleUpload = async () => {
    if (!selectedFile) return;
    setUploading(true);
    setProgress(5);
    setError(null);
    setResult(null);

    const token = localStorage.getItem("insider_guard_token");
    const formData = new FormData();
    formData.append("file", selectedFile);

    // Slower progress ramp for large files — stalls at 80% until server responds
    let tick = 0;
    const progressInterval = setInterval(() => {
      tick++;
      setProgress((p) => {
        if (p >= 80) return p; // hold at 80 — wait for server
        const increment = tick < 5 ? 12 : tick < 15 ? 5 : 2;
        return Math.min(p + increment, 80);
      });
    }, 600);

    try {
      const resp = await fetch("/api/logs/upload", {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      });

      clearInterval(progressInterval);
      setProgress(100);

      if (!resp.ok) {
        const data = await resp.json();
        throw new Error(data.detail || data.error || "Upload failed");
      }

      const data = await resp.json();
      setResult(data);
      queryClient.invalidateQueries({ queryKey: getGetDashboardQueryKey() });
      queryClient.invalidateQueries({ queryKey: getListAlertsQueryKey() });
      queryClient.invalidateQueries({ queryKey: getListEventsQueryKey() });
      toast({ title: "Upload successful", description: data.message });
    } catch (err: any) {
      clearInterval(progressInterval);
      setProgress(0);
      setError(err.message || "Upload failed");
      toast({ title: "Upload failed", description: err.message, variant: "destructive" });
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Upload Log Files</h1>
        <p className="text-muted-foreground text-sm mt-1">
          Upload Windows event logs for ML-powered insider threat analysis
        </p>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="xl:col-span-2 space-y-4">
          <Card>
            <CardContent className="pt-6">
              <div
                className={`border-2 border-dashed rounded-xl p-12 text-center transition-colors cursor-pointer ${
                  dragOver ? "border-primary bg-primary/5" : "border-border hover:border-primary/50 hover:bg-muted/10"
                }`}
                onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
                onDragLeave={() => setDragOver(false)}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
              >
                <Upload className={`h-10 w-10 mx-auto mb-4 transition-colors ${dragOver ? "text-primary" : "text-muted-foreground"}`} />
                <p className="text-base font-medium">Drop your log file here</p>
                <p className="text-sm text-muted-foreground mt-1">or click to browse</p>
                <p className="text-xs text-muted-foreground mt-3">Supports: .csv, .json, .evtx</p>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".csv,.json,.evtx"
                  className="hidden"
                  onChange={(e) => e.target.files?.[0] && handleFile(e.target.files[0])}
                />
              </div>

              {selectedFile && (
                <div className="mt-4 p-3 bg-muted/20 rounded-lg flex items-center gap-3 border border-border">
                  <FileText className="h-5 w-5 text-primary flex-shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium truncate">{selectedFile.name}</p>
                    <p className="text-xs text-muted-foreground">
                      {(selectedFile.size / 1024).toFixed(1)} KB
                    </p>
                  </div>
                  <button
                    onClick={(e) => { e.stopPropagation(); setSelectedFile(null); setResult(null); }}
                    className="p-1 hover:text-destructive transition-colors"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
              )}

              {uploading && (
                <div className="mt-4 space-y-2">
                  <div className="flex justify-between text-xs text-muted-foreground">
                    <span>Analyzing events...</span>
                    <span>{progress}%</span>
                  </div>
                  <Progress value={progress} className="h-1.5" />
                </div>
              )}

              {error && (
                <div className="mt-4 p-3 bg-destructive/10 border border-destructive/30 rounded-lg flex items-start gap-2">
                  <AlertCircle className="h-4 w-4 text-destructive flex-shrink-0 mt-0.5" />
                  <p className="text-sm text-destructive">{error}</p>
                </div>
              )}

              {result && (
                <div className="mt-4 p-4 bg-green-500/10 border border-green-500/30 rounded-lg space-y-2">
                  <div className="flex items-center gap-2">
                    <CheckCircle className="h-4 w-4 text-green-400" />
                    <p className="text-sm font-medium text-green-400">Analysis Complete</p>
                  </div>
                  <div className="grid grid-cols-3 gap-3 mt-3">
                    <div className="text-center">
                      <p className="text-2xl font-bold tabular-nums">{result.eventsProcessed}</p>
                      <p className="text-xs text-muted-foreground">Events Processed</p>
                    </div>
                    <div className="text-center">
                      <p className="text-2xl font-bold tabular-nums text-red-400">{result.threatsDetected}</p>
                      <p className="text-xs text-muted-foreground">Threats Detected</p>
                    </div>
                    <div className="text-center">
                      <p className="text-2xl font-bold tabular-nums text-orange-400">{result.alertsGenerated}</p>
                      <p className="text-xs text-muted-foreground">Alerts Generated</p>
                    </div>
                  </div>
                </div>
              )}

              <Button
                className="w-full mt-4"
                onClick={handleUpload}
                disabled={!selectedFile || uploading}
              >
                {uploading ? "Analyzing..." : "Analyze File"}
              </Button>
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold flex items-center gap-2">
                <Info className="h-4 w-4 text-primary" />
                Supported Formats
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              <div>
                <p className="font-medium text-xs uppercase tracking-wider text-muted-foreground mb-1">CSV Files</p>
                <p className="text-xs text-muted-foreground">Windows event logs exported as CSV. Required fields: Month, Date, Level, Component, Content, EventTemplate.</p>
              </div>
              <div>
                <p className="font-medium text-xs uppercase tracking-wider text-muted-foreground mb-1">JSON Files</p>
                <p className="text-xs text-muted-foreground">Array of event objects with EventID, TimeCreated, SubjectUserName fields from Windows Event Log.</p>
              </div>
              <div>
                <p className="font-medium text-xs uppercase tracking-wider text-muted-foreground mb-1">EVTX Files</p>
                <p className="text-xs text-muted-foreground">Windows Event Log binary files. Requires python-evtx library on the host system.</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold">ML Model</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground space-y-2">
              <p>XGBoost classifier trained on system audit logs.</p>
              <p>TF-IDF vectorization of event content for feature extraction.</p>
              <p>Risk scores 0–100 with severity classification.</p>
            </CardContent>
          </Card>

          <Card className="border-destructive/30">
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold flex items-center gap-2 text-destructive">
                <Trash2 className="h-4 w-4" />
                Danger Zone
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <p className="text-xs text-muted-foreground">
                Permanently delete all events, alerts, and risk scores. Audit logs are preserved.
              </p>
              <AlertDialog>
                <AlertDialogTrigger asChild>
                  <Button variant="destructive" size="sm" className="w-full" disabled={clearing}>
                    {clearing ? (
                      <><Loader2 className="h-3.5 w-3.5 mr-1.5 animate-spin" />Clearing…</>
                    ) : (
                      <><Trash2 className="h-3.5 w-3.5 mr-1.5" />Clear All Data</>
                    )}
                  </Button>
                </AlertDialogTrigger>
                <AlertDialogContent>
                  <AlertDialogHeader>
                    <AlertDialogTitle>Clear all platform data?</AlertDialogTitle>
                    <AlertDialogDescription>
                      This will permanently delete all events, alerts, and risk scores from the database. This action cannot be undone. Audit logs will be preserved.
                    </AlertDialogDescription>
                  </AlertDialogHeader>
                  <AlertDialogFooter>
                    <AlertDialogCancel>Cancel</AlertDialogCancel>
                    <AlertDialogAction
                      className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
                      onClick={handleClearAllData}
                    >
                      Yes, clear everything
                    </AlertDialogAction>
                  </AlertDialogFooter>
                </AlertDialogContent>
              </AlertDialog>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
