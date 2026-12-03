from __future__ import annotations

import os
import subprocess
from pathlib import Path


def convert_office_to_pdf(input_path: str) -> str | None:
    """
    Converts office file (e.g. pptx/docx) to pdf using LibreOffice headless.
    Returns output pdf path if successful, otherwise None.
    """
    src = Path(input_path)
    if not src.exists():
        return None

    out_dir = src.parent

    try:
        subprocess.run(
            [
                "libreoffice",
                "--headless",
                "--convert-to",
                "pdf",
                str(src),
                "--outdir",
                str(out_dir),
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except Exception:
        return None

    pdf_path = out_dir / f"{src.stem}.pdf"
    if pdf_path.exists():
        return str(pdf_path)

    return None