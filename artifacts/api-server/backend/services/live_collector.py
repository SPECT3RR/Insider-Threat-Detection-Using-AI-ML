import json
import logging
import os
import platform
import shutil
import subprocess
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from database import SessionLocal
from services.ingestion import ingest_raw_events

logger = logging.getLogger(__name__)

DEFAULT_INTERVAL_SECONDS = 30
MAX_BATCH_SIZE = 2000


class LinuxLogReader:
    DEFAULT_PATHS = (
        "/var/log/audit/audit.log",
        "/var/log/auth.log",
        "/var/log/secure",
        "/var/log/syslog",
        "/var/log/messages",
    )

    def __init__(self) -> None:
        configured = os.environ.get("LIVE_LOG_PATHS", "")
        candidates = (
            [item.strip() for item in configured.split(",") if item.strip()]
            if configured
            else list(self.DEFAULT_PATHS)
        )
        self.paths = [Path(item) for item in candidates]
        self.offsets: Dict[str, Dict[str, int]] = {}
        self.errors: Dict[str, str] = {}
        self.journal_cursor: Optional[str] = None

    def initialize(self) -> None:
        for path in self.paths:
            try:
                stat = path.stat()
                if not path.is_file():
                    continue
                with path.open("r", encoding="utf-8", errors="ignore"):
                    pass
                self.offsets[str(path)] = {
                    "inode": int(stat.st_ino),
                    "offset": int(stat.st_size),
                }
            except FileNotFoundError:
                continue
            except (OSError, PermissionError) as exc:
                self.errors[str(path)] = str(exc)
        if not self.offsets:
            self._initialize_journal()

    @property
    def sources(self) -> List[str]:
        sources = list(self.offsets)
        if self.journal_cursor:
            sources.append("journald")
        return sources

    def collect(self, limit: int) -> List[Dict[str, Any]]:
        if self.journal_cursor and not self.offsets:
            return self._collect_journal(limit)

        events: List[Dict[str, Any]] = []
        for path_text, cursor in list(self.offsets.items()):
            if len(events) >= limit:
                break
            path = Path(path_text)
            try:
                stat = path.stat()
                if int(stat.st_ino) != cursor["inode"] or stat.st_size < cursor["offset"]:
                    cursor["inode"] = int(stat.st_ino)
                    cursor["offset"] = 0

                with path.open("r", encoding="utf-8", errors="ignore") as handle:
                    handle.seek(cursor["offset"])
                    while len(events) < limit:
                        line = handle.readline()
                        if not line:
                            break
                        cursor["offset"] = handle.tell()
                        line = line.strip()
                        if line:
                            events.append(
                                {
                                    "Platform": "linux",
                                    "Source": path.name,
                                    "LogPath": path_text,
                                    "Message": line,
                                }
                            )
                self.errors.pop(path_text, None)
            except (OSError, PermissionError) as exc:
                self.errors[path_text] = str(exc)
        return events

    def _initialize_journal(self) -> None:
        if not shutil.which("journalctl"):
            self.errors["journald"] = "journalctl is not installed"
            return
        try:
            result = subprocess.run(
                [
                    "journalctl",
                    "-n",
                    "1",
                    "--no-pager",
                    "--output=json",
                    "--show-cursor",
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if result.returncode != 0:
                raise RuntimeError(result.stderr.strip() or "journalctl query failed")
            for line in result.stdout.splitlines():
                if line.startswith("-- cursor: "):
                    self.journal_cursor = line.removeprefix("-- cursor: ").strip()
                elif line.startswith("{"):
                    entry = json.loads(line)
                    self.journal_cursor = entry.get("__CURSOR", self.journal_cursor)
            if not self.journal_cursor:
                self.errors["journald"] = "No journal cursor was returned"
        except Exception as exc:
            self.errors["journald"] = str(exc)

    def _collect_journal(self, limit: int) -> List[Dict[str, Any]]:
        if not self.journal_cursor:
            return []
        try:
            result = subprocess.run(
                [
                    "journalctl",
                    "--after-cursor",
                    self.journal_cursor,
                    "-n",
                    str(limit),
                    "--no-pager",
                    "--output=json",
                    "--show-cursor",
                ],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            if result.returncode != 0:
                raise RuntimeError(result.stderr.strip() or "journalctl query failed")

            events: List[Dict[str, Any]] = []
            for line in result.stdout.splitlines():
                if line.startswith("-- cursor: "):
                    self.journal_cursor = line.removeprefix("-- cursor: ").strip()
                    continue
                if not line.startswith("{"):
                    continue
                entry = json.loads(line)
                self.journal_cursor = entry.get("__CURSOR", self.journal_cursor)
                timestamp = entry.get("__REALTIME_TIMESTAMP")
                time_created = ""
                if timestamp:
                    time_created = datetime.fromtimestamp(
                        int(timestamp) / 1_000_000
                    ).isoformat()
                events.append(
                    {
                        "Platform": "linux",
                        "Source": entry.get(
                            "SYSLOG_IDENTIFIER", entry.get("_COMM", "journald")
                        ),
                        "Message": entry.get("MESSAGE", ""),
                        "TimeCreated": time_created,
                        "PID": entry.get("_PID", "0"),
                        "SubjectUserName": entry.get("_UID", ""),
                    }
                )
            self.errors.pop("journald", None)
            return events
        except Exception as exc:
            self.errors["journald"] = str(exc)
            raise


class WindowsEventReader:
    def __init__(self) -> None:
        configured = os.environ.get(
            "WINDOWS_EVENT_CHANNELS", "Security,System,Application"
        )
        self.channels = [
            channel.strip() for channel in configured.split(",") if channel.strip()
        ]
        self.cursors: Dict[str, int] = {}
        self.errors: Dict[str, str] = {}
        self.last_poll = datetime.utcnow()

    def _run_powershell(
        self, script: str, extra_env: Optional[Dict[str, str]] = None
    ) -> Any:
        env = os.environ.copy()
        if extra_env:
            env.update(extra_env)
        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoLogo",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                script,
            ],
            capture_output=True,
            text=True,
            timeout=25,
            env=env,
            creationflags=creation_flags,
            check=False,
        )
        if result.returncode != 0 and not result.stdout.strip():
            raise RuntimeError(result.stderr.strip() or "PowerShell event query failed")
        output = result.stdout.strip()
        return json.loads(output) if output else []

    def initialize(self) -> None:
        script = r"""
$result = @()
foreach ($name in ($env:INSIDER_GUARD_CHANNELS -split ',')) {
  try {
    $event = Get-WinEvent -LogName $name -MaxEvents 1 -ErrorAction Stop
    $result += [PSCustomObject]@{
      Channel = $name
      RecordId = [long]$event.RecordId
      Error = $null
    }
  } catch {
    $result += [PSCustomObject]@{
      Channel = $name
      RecordId = 0
      Error = $_.Exception.Message
    }
  }
}
ConvertTo-Json -InputObject @($result) -Compress
"""
        rows = self._run_powershell(
            script, {"INSIDER_GUARD_CHANNELS": ",".join(self.channels)}
        )
        if isinstance(rows, dict):
            rows = [rows]
        for row in rows:
            channel = str(row.get("Channel", ""))
            error = row.get("Error")
            if error:
                self.errors[channel] = str(error)
            else:
                self.cursors[channel] = int(row.get("RecordId") or 0)

    @property
    def sources(self) -> List[str]:
        return list(self.cursors)

    def collect(self, limit: int) -> List[Dict[str, Any]]:
        if not self.cursors:
            return []

        now = datetime.utcnow()
        lookback = max(60, int((now - self.last_poll).total_seconds()) + 10)
        self.last_poll = now
        script = r"""
$cursorData = ConvertFrom-Json $env:INSIDER_GUARD_CURSORS
$result = @()
$remaining = [int]$env:INSIDER_GUARD_LIMIT
$since = (Get-Date).AddSeconds(-[int]$env:INSIDER_GUARD_LOOKBACK)
foreach ($name in ($env:INSIDER_GUARD_CHANNELS -split ',')) {
  if ($remaining -le 0) { break }
  try {
    $cursor = [long]($cursorData.$name)
    $events = Get-WinEvent -FilterHashtable @{
      LogName = $name
      StartTime = $since
    } -ErrorAction Stop |
      Where-Object { $_.RecordId -gt $cursor } |
      Sort-Object RecordId |
      Select-Object -First $remaining
    foreach ($event in $events) {
      $result += [PSCustomObject]@{
        EventID = [int]$event.Id
        RecordId = [long]$event.RecordId
        TimeCreated = $event.TimeCreated.ToString("o")
        TimeCreatedUtc = $event.TimeCreated.ToUniversalTime().ToString("o")
        Channel = $event.LogName
        ProviderName = $event.ProviderName
        Level = $event.LevelDisplayName
        Message = $event.Message
        MachineName = $event.MachineName
        UserId = if ($event.UserId) { $event.UserId.Value } else { $null }
        Xml = $event.ToXml()
      }
      $remaining--
      if ($remaining -le 0) { break }
    }
  } catch {}
}
ConvertTo-Json -InputObject @($result) -Depth 4 -Compress
"""
        channels = list(self.cursors)
        rows = self._run_powershell(
            script,
            {
                "INSIDER_GUARD_CHANNELS": ",".join(channels),
                "INSIDER_GUARD_CURSORS": json.dumps(self.cursors),
                "INSIDER_GUARD_LIMIT": str(limit),
                "INSIDER_GUARD_LOOKBACK": str(lookback),
            },
        )
        if isinstance(rows, dict):
            rows = [rows]
        for row in rows:
            channel = str(row.get("Channel", ""))
            record_id = int(row.get("RecordId") or 0)
            self.cursors[channel] = max(self.cursors.get(channel, 0), record_id)
        return rows


class LiveLogCollector:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._reader: Optional[Any] = None
        self._interval_seconds = DEFAULT_INTERVAL_SECONDS
        self._started_at: Optional[datetime] = None
        self._last_batch_at: Optional[datetime] = None
        self._next_batch_at: Optional[datetime] = None
        self._last_error: Optional[str] = None
        self._last_result: Dict[str, Any] = {
            "eventsProcessed": 0,
            "threatsDetected": 0,
            "alertsGenerated": 0,
        }
        self._total_events = 0
        self._total_threats = 0
        self._total_alerts = 0

    def _new_reader(self) -> Any:
        if platform.system().lower() == "windows":
            return WindowsEventReader()
        return LinuxLogReader()

    def start(self, interval_seconds: int = DEFAULT_INTERVAL_SECONDS) -> bool:
        interval_seconds = max(5, min(int(interval_seconds), 3600))
        with self._lock:
            if self._thread and self._thread.is_alive():
                return False
            self._interval_seconds = interval_seconds
            self._stop_event.clear()
            self._started_at = datetime.utcnow()
            self._last_error = None
            self._reader = None
            self._thread = threading.Thread(
                target=self._run, name="insiderguard-live-logs", daemon=True
            )
            self._thread.start()
        return True

    def stop(self) -> bool:
        with self._lock:
            thread = self._thread
            if not thread or not thread.is_alive():
                return False
            self._stop_event.set()
        thread.join(timeout=5)
        return True

    def _run(self) -> None:
        try:
            reader = self._new_reader()
            reader.initialize()
            with self._lock:
                self._reader = reader
                self._next_batch_at = datetime.utcnow() + timedelta(
                    seconds=self._interval_seconds
                )
                if not reader.sources:
                    details = "; ".join(
                        f"{key}: {value}" for key, value in reader.errors.items()
                    )
                    self._last_error = details or "No readable system log sources found"

            while not self._stop_event.wait(self._interval_seconds):
                self._collect_batch()
                with self._lock:
                    self._next_batch_at = datetime.utcnow() + timedelta(
                        seconds=self._interval_seconds
                    )
        except Exception as exc:
            logger.exception("Live log collector stopped unexpectedly")
            with self._lock:
                self._last_error = str(exc)
        finally:
            with self._lock:
                self._next_batch_at = None

    def _collect_batch(self) -> None:
        reader = self._reader
        if reader is None:
            return
        db = SessionLocal()
        try:
            raw_events = reader.collect(MAX_BATCH_SIZE)
            result = ingest_raw_events(db, raw_events, source="live-host")
            now = datetime.utcnow()
            with self._lock:
                self._last_batch_at = now
                self._last_result = result
                self._total_events += result["eventsProcessed"]
                self._total_threats += result["threatsDetected"]
                self._total_alerts += result["alertsGenerated"]
                if reader.sources:
                    self._last_error = None
                else:
                    self._last_error = "No readable system log sources found"
        except Exception as exc:
            db.rollback()
            logger.exception("Live log batch failed")
            with self._lock:
                self._last_batch_at = datetime.utcnow()
                self._last_error = str(exc)
        finally:
            db.close()

    def status(self) -> Dict[str, Any]:
        with self._lock:
            running = bool(self._thread and self._thread.is_alive())
            reader = self._reader
            return {
                "running": running,
                "platform": platform.system().lower(),
                "intervalSeconds": self._interval_seconds,
                "batchSizeLimit": MAX_BATCH_SIZE,
                "sources": reader.sources if reader else [],
                "sourceErrors": dict(reader.errors) if reader else {},
                "startedAt": self._iso(self._started_at),
                "lastBatchAt": self._iso(self._last_batch_at),
                "nextBatchAt": self._iso(self._next_batch_at),
                "lastError": self._last_error,
                "lastBatch": dict(self._last_result),
                "totals": {
                    "eventsProcessed": self._total_events,
                    "threatsDetected": self._total_threats,
                    "alertsGenerated": self._total_alerts,
                },
            }

    @staticmethod
    def _iso(value: Optional[datetime]) -> Optional[str]:
        return value.isoformat() + "Z" if value else None


live_log_collector = LiveLogCollector()
