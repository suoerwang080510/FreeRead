"""Persistent, resumable translation task queue for FreeRead V1.2.3.

The queue stores source and translated chunks in SQLite. Translation itself is
performed by the existing local CTranslate2 engine; no remote API is used.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable

class TaskManager:
    def __init__(self, db_path: Path, translate: Callable[[str, dict, bool], tuple[str, list[str]]],
                 get_terms: Callable[[], dict], max_attempts: int = 3):
        self.db_path = Path(db_path)
        self.translate = translate
        self.get_terms = get_terms
        self.max_attempts = max_attempts
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self._closed = False
        self._lock = threading.RLock()
        self._init_db()

    @contextmanager
    def _connect(self):
        c = sqlite3.connect(self.db_path, timeout=30)
        c.row_factory = sqlite3.Row
        try:
            c.execute("PRAGMA busy_timeout=30000")
            yield c
            c.commit()
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def _init_db(self):
        with self._connect() as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("""CREATE TABLE IF NOT EXISTS translation_tasks (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, filename TEXT NOT NULL,
                file_sha256 TEXT NOT NULL, mode TEXT NOT NULL,
                page_start INTEGER, page_end INTEGER, academic INTEGER NOT NULL,
                status TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL,
                error TEXT NOT NULL DEFAULT ''
            )""")
            c.execute("""CREATE TABLE IF NOT EXISTS translation_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,
                seq INTEGER NOT NULL, page_no INTEGER, source TEXT NOT NULL,
                translation TEXT NOT NULL DEFAULT '', warning TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending', attempts INTEGER NOT NULL DEFAULT 0,
                error TEXT NOT NULL DEFAULT '', UNIQUE(task_id, seq),
                FOREIGN KEY(task_id) REFERENCES translation_tasks(id) ON DELETE CASCADE
            )""")
            c.execute("CREATE INDEX IF NOT EXISTS idx_chunks_task_status ON translation_chunks(task_id,status,seq)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_tasks_status_created ON translation_tasks(status,created)")

    def start(self):
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._closed = False
            with self._connect() as c:
                # A process may have exited while a task was in progress.
                c.execute("UPDATE translation_tasks SET status='queued', updated=? WHERE status='running'",
                          (self._now(),))
                c.execute("UPDATE translation_tasks SET status='paused', updated=? WHERE status='pause_requested'",
                          (self._now(),))
                c.execute("UPDATE translation_chunks SET status='pending' WHERE status='running'")
            self._thread = threading.Thread(target=self._worker, name="FreeReadTaskWorker", daemon=True)
            self._thread.start()
            self._wake.set()

    def close(self, timeout: float = 30.0):
        """Stop the worker and wait for it to release any SQLite connection.

        Waiting is important on Windows: deleting a temporary data directory while
        the worker still owns freeread.sqlite3 raises PermissionError [WinError 32].
        Returns True when the worker has exited, False if it exceeded the timeout.
        """
        self._closed = True
        self._wake.set()
        thread = self._thread
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=max(0.0, timeout))
        return not (thread and thread.is_alive())

    @staticmethod
    def _now():
        return datetime.now().isoformat(timespec="seconds")

    def create(self, *, title: str, filename: str, file_sha256: str, mode: str,
               page_start: int | None, page_end: int | None, academic: bool,
               chunks: Iterable[tuple[int | None, str]]) -> str:
        items = [(p, s.strip()) for p, s in chunks if s and s.strip()]
        if not items:
            raise ValueError("所选范围内没有可翻译的正文")
        tid = str(uuid.uuid4())
        now = self._now()
        with self._connect() as c:
            c.execute("""INSERT INTO translation_tasks
                (id,title,filename,file_sha256,mode,page_start,page_end,academic,status,created,updated)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (tid, title[:300], filename[:500], file_sha256, mode,
                 page_start, page_end, int(academic), "queued", now, now))
            c.executemany("""INSERT INTO translation_chunks
                (task_id,seq,page_no,source,status) VALUES (?,?,?,?, 'pending')""",
                [(tid, i, p, s) for i, (p, s) in enumerate(items, 1)])
        self._wake.set()
        return tid

    def _worker(self):
        while not self._closed:
            task = None
            try:
                with self._connect() as c:
                    task = c.execute("SELECT id,academic FROM translation_tasks WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
                    if task:
                        c.execute("UPDATE translation_tasks SET status='running',updated=? WHERE id=? AND status='queued'",
                                  (self._now(), task["id"]))
                if not task:
                    self._wake.wait(1.0)
                    self._wake.clear()
                    continue
                self._run_task(task["id"], bool(task["academic"]))
            except Exception:
                # Keep the worker alive; task-specific errors are persisted below.
                time.sleep(0.5)


    @staticmethod
    def _split_for_length_retry(source: str):
        """Split a too-long source chunk without dropping content."""
        text = source.strip()
        if len(text) < 80:
            return None
        mid = len(text) // 2
        low, high = int(len(text) * 0.35), int(len(text) * 0.65)
        candidates = []
        for marker in (". ", "? ", "! ", "; ", ": ", ".\n", "?\n", "!\n"):
            pos = text.find(marker, low, high)
            while pos >= 0:
                candidates.append(pos + len(marker))
                pos = text.find(marker, pos + 1, high)
        if candidates:
            cut = min(candidates, key=lambda x: abs(x - mid))
        else:
            spaces = [i + 1 for i in range(low, min(high, len(text))) if text[i].isspace()]
            cut = min(spaces, key=lambda x: abs(x - mid)) if spaces else mid
        left, right = text[:cut].strip(), text[cut:].strip()
        return (left, right) if left and right else None

    def _requeue_split_chunk(self, row):
        """Replace one oversized chunk with two ordered pending chunks."""
        parts = self._split_for_length_retry(row["source"])
        if not parts:
            return False
        seq = int(row["seq"])
        with self._connect() as c:
            # Move following sequence numbers out of the way, then shift by one.
            c.execute("UPDATE translation_chunks SET seq=seq+1000000 WHERE task_id=? AND seq>?",
                      (row["task_id"], seq))
            c.execute("UPDATE translation_chunks SET seq=seq-999999 WHERE task_id=? AND seq>=?",
                      (row["task_id"], seq + 1000001))
            c.execute("""UPDATE translation_chunks
                SET source=?,translation='',warning='',status='pending',attempts=0,error=''
                WHERE id=?""", (parts[0], row["id"]))
            c.execute("""INSERT INTO translation_chunks
                (task_id,seq,page_no,source,status,attempts) VALUES (?,?,?,?,'pending',0)""",
                (row["task_id"], seq + 1, row["page_no"], parts[1]))
            c.execute("UPDATE translation_tasks SET updated=?,error=? WHERE id=?",
                      (self._now(), "检测到超长段落，已自动拆分并继续翻译", row["task_id"]))
        return True

    def _run_task(self, task_id: str, academic: bool):
        while not self._closed:
            with self._connect() as c:
                task = c.execute("SELECT status FROM translation_tasks WHERE id=?", (task_id,)).fetchone()
                if not task:
                    return
                if task["status"] in ("paused", "pause_requested", "cancelled"):
                    if task["status"] == "pause_requested":
                        c.execute("UPDATE translation_tasks SET status='paused',updated=? WHERE id=?",
                                  (self._now(), task_id))
                    return
                row = c.execute("""SELECT * FROM translation_chunks
                    WHERE task_id=? AND status='pending' ORDER BY seq LIMIT 1""", (task_id,)).fetchone()
                if not row:
                    failed = c.execute("SELECT COUNT(*) FROM translation_chunks WHERE task_id=? AND status='failed'",
                                       (task_id,)).fetchone()[0]
                    final = "failed" if failed else "completed"
                    c.execute("UPDATE translation_tasks SET status=?,updated=?,error=? WHERE id=?",
                              (final, self._now(), "存在翻译失败的段落" if failed else "", task_id))
                    return
                c.execute("UPDATE translation_chunks SET status='running' WHERE id=?", (row["id"],))
            try:
                translated, warnings = self.translate(row["source"], self.get_terms(), academic)
                if not translated or not translated.strip():
                    raise RuntimeError("模型返回空译文")
                with self._connect() as c:
                    c.execute("""UPDATE translation_chunks SET translation=?,warning=?,status='completed',
                        error='' WHERE id=?""",
                        (translated, "；".join(warnings or []), row["id"]))
                    c.execute("UPDATE translation_tasks SET updated=? WHERE id=?", (self._now(), task_id))
            except Exception as exc:
                message = str(exc)
                lower = message.casefold()
                is_length_error = ("长度上限" in message or "length limit" in lower
                                   or "maximum sequence" in lower or "max decoding" in lower
                                   or "too long" in lower)
                if is_length_error and self._requeue_split_chunk(row):
                    # Do not consume retry attempts for a recoverable length error.
                    continue
                attempts = int(row["attempts"]) + 1
                status = "pending" if attempts < self.max_attempts else "failed"
                with self._connect() as c:
                    c.execute("""UPDATE translation_chunks SET attempts=?,status=?,error=? WHERE id=?""",
                              (attempts, status, str(exc)[:1500], row["id"]))
                    c.execute("UPDATE translation_tasks SET updated=?,error=? WHERE id=?",
                              (self._now(), str(exc)[:1500], task_id))
                if status == "pending":
                    time.sleep(min(2 ** attempts, 8))
            # Pause/cancel is checked between chunks, never in the middle of a model call.
        with self._connect() as c:
            c.execute("UPDATE translation_tasks SET status='paused',updated=? WHERE id=? AND status='running'",
                      (self._now(), task_id))

    def pause(self, task_id: str):
        with self._connect() as c:
            row = c.execute("SELECT status FROM translation_tasks WHERE id=?", (task_id,)).fetchone()
            if not row:
                raise KeyError(task_id)
            if row["status"] == "queued":
                c.execute("UPDATE translation_tasks SET status='paused',updated=? WHERE id=?",
                          (self._now(), task_id))
                return "paused"
            if row["status"] == "running":
                c.execute("UPDATE translation_tasks SET status='pause_requested',updated=? WHERE id=?",
                          (self._now(), task_id))
                self._wake.set()
                return "pause_requested"
            return row["status"]

    def resume(self, task_id: str):
        with self._connect() as c:
            row = c.execute("SELECT status FROM translation_tasks WHERE id=?", (task_id,)).fetchone()
            if not row: raise KeyError(task_id)
            if row["status"] not in ("paused", "failed", "pause_requested"):
                return row["status"]
            c.execute("UPDATE translation_chunks SET status='pending',attempts=0,error='' WHERE task_id=? AND status='failed'",
                      (task_id,))
            c.execute("UPDATE translation_tasks SET status='queued',error='',updated=? WHERE id=?",
                      (self._now(), task_id))
        self._wake.set()
        return "queued"

    def retry_failed(self, task_id: str):
        return self.resume(task_id)

    def get(self, task_id: str):
        with self._connect() as c:
            task = c.execute("SELECT * FROM translation_tasks WHERE id=?", (task_id,)).fetchone()
            if not task: raise KeyError(task_id)
            counts = {r["status"]: r["n"] for r in c.execute(
                "SELECT status,COUNT(*) n FROM translation_chunks WHERE task_id=? GROUP BY status", (task_id,))}
            total = sum(counts.values())
            completed = counts.get("completed", 0)
            rows = c.execute("""SELECT seq,page_no,source,translation,warning,status,attempts,error
                FROM translation_chunks WHERE task_id=? ORDER BY seq""", (task_id,)).fetchall()
        result = dict(task)
        result.update({"total_chunks": total, "completed_chunks": completed,
                       "failed_chunks": counts.get("failed", 0),
                       "progress": round(completed / total * 100, 1) if total else 0,
                       "chunks": [dict(x) for x in rows]})
        return result

    def list(self):
        with self._connect() as c:
            rows = c.execute("""
                SELECT t.*,
                    COUNT(ch.id) AS total_chunks,
                    SUM(CASE WHEN ch.status='completed' THEN 1 ELSE 0 END) AS completed_chunks,
                    SUM(CASE WHEN ch.status='failed' THEN 1 ELSE 0 END) AS failed_chunks
                FROM translation_tasks t
                LEFT JOIN translation_chunks ch ON ch.task_id=t.id
                GROUP BY t.id
                ORDER BY t.created DESC LIMIT 100
            """).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            total = item.pop("total_chunks") or 0
            completed = item.pop("completed_chunks") or 0
            item["total_chunks"] = total
            item["completed_chunks"] = completed
            item["failed_chunks"] = item.pop("failed_chunks") or 0
            item["progress"] = round(completed / total * 100, 1) if total else 0
            result.append(item)
        return result

    def delete(self, task_id: str):
        with self._connect() as c:
            c.execute("DELETE FROM translation_chunks WHERE task_id=?", (task_id,))
            cur = c.execute("DELETE FROM translation_tasks WHERE id=?", (task_id,))
            if cur.rowcount == 0: raise KeyError(task_id)
