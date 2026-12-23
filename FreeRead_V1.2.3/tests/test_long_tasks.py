import tempfile
import time
import unittest
from pathlib import Path
from docx import Document
import io

from pdf_processor import extract_task_chunks
from task_manager import TaskManager

class DocumentTaskTests(unittest.TestCase):
    def test_docx_extracts_paragraphs_and_tables(self):
        buf = io.BytesIO()
        doc = Document()
        doc.add_paragraph("First paragraph.")
        table = doc.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Term"
        table.cell(0, 1).text = "Definition"
        doc.save(buf)
        chunks, warnings, count, start, end = extract_task_chunks("paper.docx", buf.getvalue())
        self.assertEqual([x[1] for x in chunks], ["First paragraph.", "Term | Definition"])
        self.assertIsNone(count)
        self.assertTrue(warnings)

    def test_txt_chunking_keeps_all_content(self):
        text = ("A sentence. " * 200) + "\n\nSecond paragraph."
        chunks, _, _, _, _ = extract_task_chunks("paper.txt", text.encode("utf-8"))
        self.assertTrue(all(len(item[1]) <= 1200 for item in chunks))
        self.assertIn("Second paragraph.", " ".join(x[1] for x in chunks))

    def test_task_auto_saves_and_completes(self):
        with tempfile.TemporaryDirectory() as tmp:
            calls = []
            def translate(source, terms, academic):
                calls.append(source)
                return "译文：" + source, []
            manager = TaskManager(Path(tmp) / "tasks.sqlite3", translate, lambda: {})
            task_id = manager.create(
                title="Test", filename="paper.txt", file_sha256="abc", mode="full",
                page_start=None, page_end=None, academic=True,
                chunks=[(None, "First."), (None, "Second.")]
            )
            manager.start()
            deadline = time.time() + 10
            task = manager.get(task_id)
            while task["status"] not in ("completed", "failed") and time.time() < deadline:
                time.sleep(0.05)
                task = manager.get(task_id)
            manager.close()
            self.assertEqual(task["status"], "completed")
            self.assertEqual(task["completed_chunks"], 2)
            self.assertEqual([x["translation"] for x in task["chunks"]], ["译文：First.", "译文：Second."])

    def test_failed_chunk_can_be_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            attempts = {"n": 0}
            def translate(source, terms, academic):
                attempts["n"] += 1
                if attempts["n"] <= 1:
                    raise RuntimeError("temporary failure")
                return "恢复后的译文", []
            manager = TaskManager(Path(tmp) / "tasks.sqlite3", translate, lambda: {}, max_attempts=1)
            task_id = manager.create(
                title="Retry", filename="paper.txt", file_sha256="def", mode="full",
                page_start=None, page_end=None, academic=True, chunks=[(None, "Retry me.")]
            )
            manager.start()
            deadline = time.time() + 5
            task = manager.get(task_id)
            while task["status"] not in ("failed", "completed") and time.time() < deadline:
                time.sleep(0.05)
                task = manager.get(task_id)
            self.assertEqual(task["status"], "failed")
            manager.retry_failed(task_id)
            deadline = time.time() + 5
            task = manager.get(task_id)
            while task["status"] not in ("failed", "completed") and time.time() < deadline:
                time.sleep(0.05)
                task = manager.get(task_id)
            manager.close()
            self.assertEqual(task["status"], "completed")
            self.assertEqual(task["chunks"][0]["translation"], "恢复后的译文")

    def test_length_limit_chunk_is_auto_split_and_translation_continues(self):
        with tempfile.TemporaryDirectory() as tmp:
            calls = []
            def translate(source, terms, academic):
                calls.append(source)
                if len(source) > 90:
                    raise RuntimeError("译文达到模型长度上限，请缩短原文段落重试")
                return "译文：" + source, []
            manager = TaskManager(Path(tmp) / "split.sqlite3", translate, lambda: {}, max_attempts=1)
            long_text = "Sentence one contains enough English words to be split safely. " * 4
            task_id = manager.create(
                title="Auto split", filename="paper.txt", file_sha256="split", mode="full",
                page_start=None, page_end=None, academic=True, chunks=[(None, long_text), (None, "Next paragraph.")]
            )
            manager.start()
            deadline = time.time() + 8
            task = manager.get(task_id)
            while task["status"] not in ("completed", "failed") and time.time() < deadline:
                time.sleep(0.05); task = manager.get(task_id)
            manager.close()
            self.assertEqual(task["status"], "completed")
            self.assertEqual(task["failed_chunks"], 0)
            self.assertGreater(task["total_chunks"], 2)
            self.assertEqual(task["completed_chunks"], task["total_chunks"])
            self.assertIn("Next paragraph.", " ".join(x["source"] for x in task["chunks"]))

    def test_api_creates_resumable_text_task(self):
        import app as application
        from fastapi.testclient import TestClient
        original = application.task_manager.translate
        application.task_manager.translate = lambda source, terms, academic: ("中文：" + source, [])
        headers = {"host": "127.0.0.1:8765", "X-FreeRead-Token": application.TOKEN}
        try:
            with TestClient(application.app) as client:
                response = client.post(
                    "/api/tasks", headers=headers,
                    files={"file": ("sample.txt", b"First paragraph.\n\nSecond paragraph.", "text/plain")},
                    data={"academic": "true"}
                )
                self.assertEqual(response.status_code, 200, response.text)
                task_id = response.json()["id"]
                deadline = time.time() + 5
                task = client.get("/api/tasks/" + task_id, headers=headers).json()
                while task["status"] not in ("completed", "failed") and time.time() < deadline:
                    time.sleep(0.05)
                    task = client.get("/api/tasks/" + task_id, headers=headers).json()
                self.assertEqual(task["status"], "completed")
                self.assertEqual(task["completed_chunks"], 2)
        finally:
            application.task_manager.translate = original

    def test_running_task_recovers_after_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "restart.sqlite3"
            first = TaskManager(db_path, lambda source, terms, academic: ("old", []), lambda: {})
            task_id = first.create(
                title="Restart", filename="paper.txt", file_sha256="ghi", mode="full",
                page_start=None, page_end=None, academic=True, chunks=[(None, "Recover this.")]
            )
            with first._connect() as c:
                c.execute("UPDATE translation_tasks SET status='running' WHERE id=?", (task_id,))
                c.execute("UPDATE translation_chunks SET status='running' WHERE task_id=?", (task_id,))
            second = TaskManager(db_path, lambda source, terms, academic: ("恢复成功", []), lambda: {})
            second.start()
            deadline = time.time() + 5
            task = second.get(task_id)
            while task["status"] not in ("completed", "failed") and time.time() < deadline:
                time.sleep(0.05)
                task = second.get(task_id)
            second.close()
            self.assertEqual(task["status"], "completed")
            self.assertEqual(task["chunks"][0]["translation"], "恢复成功")

if __name__ == "__main__":
    unittest.main()
