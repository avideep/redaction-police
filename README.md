# Redaction detection (visual-only)

This folder contains `sample_redacted_document.py`, a script that detects visible redactions (dark filled rectangles) in PDF pages by rasterizing pages and analyzing pixel data.

Requirements
- Python 3.8+
- Python packages (install with pip):
  - `Pillow`
  - `numpy`
  - `pdf2image`
- System dependency:
  - `poppler` (provides `pdfinfo` and `pdftoppm`) — required by `pdf2image` to rasterize PDF pages.

macOS (recommended)
1. Install Homebrew (if not installed):
   ```bash
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   ```
2. Install Poppler:
   ```bash
   brew install poppler
   ```
3. Install Python packages (system Python on macOS):
   ```bash
   /usr/bin/python3 -m pip install --user --upgrade pip
   /usr/bin/python3 -m pip install --user -r requirements.txt
   ```

Ubuntu / Debian
1. Install Poppler utilities:
   ```bash
   sudo apt-get update
   sudo apt-get install -y poppler-utils
   ```
2. Install Python packages:
   ```bash
   python3 -m pip install --user --upgrade pip
   python3 -m pip install --user -r requirements.txt
   ```

Windows
1. Install Poppler for Windows:
   - Option A: Chocolatey (recommended):
     ```powershell
     choco install poppler
     ```
   - Option B: Download a Poppler binary (e.g., from the conda-forge build or third-party), unzip and add its `bin` directory to your PATH.
2. Install Python packages:
   ```powershell
   python -m pip install --user --upgrade pip
   python -m pip install --user -r requirements.txt
   ```

Usage
```bash
python3 sample_redacted_document.py sample.pdf --report-dir report --save-pdf-overlays
```

Output
- `report/report.json` — JSON report with detected bounding boxes in pixel coordinates.
- `report/page_#_overlay.png` — overlay images with redaction boxes drawn.
- `report/overlays.pdf` — combined overlays PDF (if `--save-pdf-overlays` used).

Notes
- If you prefer to avoid system dependencies, an alternative is to use `pymupdf` (PyMuPDF) for rendering inside Python; that would require modifying the script.
