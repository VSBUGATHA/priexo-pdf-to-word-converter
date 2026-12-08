<p align="center">
  <img src="assets/priexo_logo.png" alt="Priexo PDF to Word Converter Logo" width="128" />
</p>

<h1 align="center">Priexo PDF to Word Converter</h1>

<p align="center">
  A fast, self-contained Windows desktop application for converting PDF documents into editable Microsoft Word (<code>.docx</code>) files with layout preservation, batch processing, live page preview, and encrypted PDF support.
</p>

---

## Key Features & Highlights

### 1. Three Flexible Conversion Modes
- **Exact Layout (`pdf2docx`)** — Reconstructs paragraphs, multi-column layouts, tables (borders, shading, cell structure), font styles, colors, and embedded images into editable Word documents.
- **Reflowable Text (`PyMuPDF` + `python-docx`)** — Extracts clean, continuous paragraphs with automatic heading detection, bold/italic/color preservation, and optional embedded images for effortless editing.
- **Page Images (Visual Fidelity)** — Renders each PDF page at configurable resolution (**72–400 DPI**) onto matching-size Word pages for 100% visual fidelity on scanned, CAD, or complex vector documents.

### 2. Batch Queue & Drag-and-Drop Workflow
- **Drag & Drop** individual `.pdf` files or entire folders directly onto the application window (recursive folder import included).
- **Per-Row Controls** — Edit page ranges inline, unlock encrypted files, open converted `.docx` outputs directly with **Open DOCX**, or delete individual items anytime with the **Remove** button.
- **Background Conversion & Safe Cancellation** — Runs conversions on a dedicated Qt worker thread (`BatchConvertWorker`) with per-file percentage progress, an overall batch progress bar, a collapsible **Activity Log**, and clean **Stop** cancellation.

### 3. Custom Page Ranges & Encrypted PDF Support
- **Flexible Page Selection** — Convert `All` pages or custom ranges per file or across selected files (e.g., `1-3, 5`).
- **Password-Protected PDFs** — Automatically detects encrypted PDFs (`Locked` badge) and provides an unlock dialog with a **"Try this password for all other locked PDFs in queue"** option.

### 4. Built-In Live PDF Preview Pane
- Inspect pages before converting with **Fit Width** auto-scaling, manual zoom (`-` / `+`), and page navigation (`Prev` / page spinbox / `Next`) powered by PyMuPDF.

### 5. Output Flexibility & Multi-PDF Merging
- **Merge into Single DOCX** — Combine multiple converted PDFs (and custom page ranges from each) into one `.docx` file while preserving tables, text, page breaks, and distinct embedded images.
- **Output Destination & Conflict Handling** — Save alongside source files or to a custom folder, with configurable conflict policies (**Auto-rename**, **Overwrite**, or **Skip**), plus optional auto-open output folder on completion.

### 6. Portable Single-File Windows Executable
- Built with a custom **PDF + Word** application icon (`assets/priexo_icon.ico`) and Fusion light-palette styling for crisp readability even when Windows Dark Mode is enabled.
- Packages into a single standalone `Priexo PDF to Word Converter.exe` with no external Python installation required.

---

## Project Structure

```text
priexo-pdf-to-word-converter/
├── assets/
│   ├── priexo_icon.ico          # Multi-resolution PDF + Word Windows icon
│   └── priexo_logo.png          # 512x512 application logo
├── scripts/
│   ├── generate_icon.py         # Pillow script that generates the icon & logo
│   └── version_info.txt         # Windows executable version resource
├── src/priexo_converter/
│   ├── __main__.py              # Application entry point
│   ├── app.py                   # QApplication bootstrap & Fusion light palette
│   ├── models.py                # ConversionJob, settings, and page-range parser
│   ├── engine.py                # Inspection, rendering, 3 conversion modes & DOCX merger
│   ├── worker.py                # Background Qt batch conversion thread
│   └── ui/
│       ├── main_window.py       # Main desktop window & batch queue table
│       ├── preview_panel.py     # Live PDF preview pane with Fit Width & zoom
│       ├── password_dialog.py   # Password prompt for encrypted PDFs
│       ├── settings_dialog.py   # Preferences dialog (mode, DPI, conflict policy)
│       └── theme.py             # QSS styling & bundled asset resolution
├── tests/
│   ├── conftest.py              # Synthetic PDF fixtures (tables, images, AES-256 encrypted)
│   ├── test_engine.py           # Engine, encryption, conflict policy & merge tests
│   ├── test_page_range.py       # Page range parser validation tests
│   └── test_ui_smoke.py         # Offscreen Qt UI smoke test
├── Priexo PDF to Word Converter.spec
└── pyproject.toml
```

---

## Running from Source

Requires **Python 3.11 or 3.12**:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install PySide6 "PyMuPDF>=1.24.0,<1.26.0" pdf2docx python-docx Pillow
python -m priexo_converter
```

Or with `uv`:

```powershell
uv sync
uv run python -m priexo_converter
```

---

## Running Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```

---

## Building the Standalone Windows `.exe`

```powershell
.\.venv\Scripts\pyinstaller.exe --noconfirm "Priexo PDF to Word Converter.spec"
```

The single-file executable is written to `dist\Priexo PDF to Word Converter.exe`.

> **Note:** Because the packaged `.exe` (~128 MB) exceeds GitHub's 100 MB regular file limit, distribute the binary via **GitHub Releases** rather than committing `dist/` directly to git.
