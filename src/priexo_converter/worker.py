"""Background Qt worker thread for batch PDF-to-Word conversion."""

from __future__ import annotations

import shutil
import tempfile
import threading
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from .engine import convert_single_job, merge_docx_files, resolve_output_path
from .models import ConversionJob, ConversionSettings, JobStatus


class BatchConvertWorker(QThread):
    """Executes a batch of ConversionJobs without blocking the UI thread."""

    job_started = Signal(int)
    job_progress = Signal(int, int, str)  # row_index, pct, message
    job_finished = Signal(int, str, str, str)  # row_index, status_val, output_path, error_msg
    overall_progress = Signal(int, int, int)  # completed_count, total_count, overall_pct
    log_message = Signal(str)
    batch_finished = Signal(int, int, int, str)  # done_count, failed_count, skipped_count, merged_path

    def __init__(
        self,
        jobs: list[tuple[int, ConversionJob]],
        settings: ConversionSettings,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._jobs = jobs
        self._settings = settings
        self._cancel_event = threading.Event()

    def cancel(self) -> None:
        self._cancel_event.set()

    def run(self) -> None:
        total = len(self._jobs)
        done_count = 0
        failed_count = 0
        skipped_count = 0
        merged_output_str = ""

        temp_dir: Path | None = None
        temp_docx_files: list[Path] = []

        if self._settings.merge_into_single_docx and total > 0:
            temp_dir = Path(tempfile.mkdtemp(prefix="priexo_merge_"))

        try:
            for idx_in_batch, (row_idx, job) in enumerate(self._jobs):
                if self._cancel_event.is_set():
                    self.job_finished.emit(
                        row_idx, JobStatus.CANCELLED.value, "", "Cancelled by user."
                    )
                    continue

                self.job_started.emit(row_idx)
                self.log_message.emit(f"Starting: {job.source_path.name}")

                def on_progress(pct: int, msg: str, _row: int = row_idx, _b_idx: int = idx_in_batch) -> None:
                    self.job_progress.emit(_row, pct, msg)
                    overall = int(((_b_idx + (pct / 100.0)) / max(1, total)) * 100)
                    self.overall_progress.emit(_b_idx, total, min(99, overall))

                override_path: Path | None = None
                if temp_dir is not None:
                    override_path = temp_dir / f"{idx_in_batch:04d}_{job.source_path.stem}.docx"

                status, out_path, msg = convert_single_job(
                    job=job,
                    settings=self._settings,
                    progress_cb=on_progress,
                    cancel_event=self._cancel_event,
                    override_output_path=override_path,
                )

                if status == JobStatus.DONE and out_path is not None:
                    done_count += 1
                    if temp_dir is not None:
                        temp_docx_files.append(out_path)
                        self.log_message.emit(f"Prepared for merge: {job.source_path.name}")
                    else:
                        self.log_message.emit(f"Converted: {job.source_path.name} -> {out_path}")
                    self.job_finished.emit(row_idx, status.value, str(out_path), "")
                elif status == JobStatus.SKIPPED:
                    skipped_count += 1
                    self.log_message.emit(f"Skipped: {job.source_path.name} ({msg})")
                    self.job_finished.emit(row_idx, status.value, "", msg)
                elif status == JobStatus.CANCELLED:
                    self.log_message.emit(f"Cancelled: {job.source_path.name}")
                    self.job_finished.emit(row_idx, status.value, "", msg)
                else:
                    failed_count += 1
                    self.log_message.emit(f"Error ({job.source_path.name}): {msg}")
                    self.job_finished.emit(row_idx, status.value, "", msg)

                self.overall_progress.emit(
                    idx_in_batch + 1,
                    total,
                    int(((idx_in_batch + 1) / max(1, total)) * 100),
                )

            # Merge temporary DOCX outputs if merge mode is active
            if (
                self._settings.merge_into_single_docx
                and temp_docx_files
                and not self._cancel_event.is_set()
            ):
                first_source = self._jobs[0][1].source_path
                merged_target = resolve_output_path(
                    first_source,
                    self._settings,
                    target_filename=self._settings.merged_filename or "Priexo_Merged_Output.docx",
                )
                if merged_target is None:
                    self.log_message.emit("Merge skipped: destination file already exists.")
                else:
                    self.log_message.emit(
                        f"Merging {len(temp_docx_files)} documents -> {merged_target.name}..."
                    )
                    merge_docx_files(temp_docx_files, merged_target)
                    merged_output_str = str(merged_target)
                    self.log_message.emit(f"Merged document saved: {merged_target}")
                    # Update completed rows to point to the merged output path
                    for row_idx, job in self._jobs:
                        if job.status == JobStatus.DONE or (
                            any(p.stem.endswith(job.source_path.stem) for p in temp_docx_files)
                        ):
                            self.job_finished.emit(
                                row_idx, JobStatus.DONE.value, merged_output_str, ""
                            )

        except Exception as exc:
            self.log_message.emit(f"Batch error: {exc}")
        finally:
            if temp_dir is not None and temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)
            self.batch_finished.emit(done_count, failed_count, skipped_count, merged_output_str)
