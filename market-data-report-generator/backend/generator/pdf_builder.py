"""
Phase 6 — PDF Export.

Converts the generated Word document to PDF using docx2pdf (which drives MS Word
on Windows). This preserves all headers, footers, branding, and image layout exactly
as in the .docx.

Falls back gracefully with a clear error if Word/conversion is unavailable.
"""
import os
import threading


def _convert_worker(docx_path: str, pdf_path: str, result: dict):
    """Runs the actual docx2pdf conversion (in its own thread so we can time it out)."""
    com_inited = False
    try:
        import pythoncom  # pywin32 — COM must be initialized per-thread
        pythoncom.CoInitialize()
        com_inited = True
    except Exception:
        pass
    try:
        from docx2pdf import convert
        convert(docx_path, pdf_path)
        result["ok"] = os.path.exists(pdf_path)
    except Exception as e:
        result["error"] = f"{e!s:.120}"
    finally:
        if com_inited:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass


def docx_to_pdf(docx_path: str, pdf_path: str = None, timeout: float = 120.0) -> str | None:
    """
    Convert a .docx to .pdf via docx2pdf (MS Word COM). Returns the PDF path, or None.

    Runs in a worker thread with a hard timeout: if Word ever hangs (a known COM risk),
    we abandon the PDF after `timeout` seconds rather than freezing the whole report — the
    .docx is always produced regardless, so the user still gets their report.
    """
    if not os.path.exists(docx_path):
        print(f"[ERROR] Source docx missing: {docx_path}")
        return None
    if pdf_path is None:
        pdf_path = os.path.splitext(docx_path)[0] + ".pdf"

    result: dict = {}
    t = threading.Thread(target=_convert_worker, args=(docx_path, pdf_path, result), daemon=True)
    t.start()
    t.join(timeout)

    if t.is_alive():
        print(f"[WARN] PDF conversion exceeded {timeout:.0f}s — skipping PDF (Word may be hung). "
              f"The .docx is still available.")
        return None
    if result.get("ok"):
        print(f"[OK] PDF saved -> {pdf_path}")
        return pdf_path
    if result.get("error"):
        print(f"[ERROR] PDF conversion failed ({result['error']})")
    else:
        print("[ERROR] docx2pdf ran but no PDF was produced")
    print("[INFO] Ensure Microsoft Word is installed and licensed for docx2pdf.")
    return None


def _test():
    from config.settings import OUTPUT_DIR
    # Find the most recent .docx in OUTPUT_DIR
    docs = [f for f in os.listdir(OUTPUT_DIR) if f.endswith(".docx")]
    if not docs:
        print("No .docx found to convert. Run docx_builder first.")
        return
    docs.sort(key=lambda f: os.path.getmtime(os.path.join(OUTPUT_DIR, f)), reverse=True)
    docx_path = os.path.join(OUTPUT_DIR, docs[0])
    print(f"Converting: {docx_path}")
    docx_to_pdf(docx_path)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    _test()
