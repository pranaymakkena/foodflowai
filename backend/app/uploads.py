"""Upload validation shared by every file-import endpoint."""
from fastapi import HTTPException

from app.config import settings

ALLOWED_EXTENSIONS = (".csv", ".xlsx", ".xls")
# XLSX files are ZIP archives; legacy XLS uses the OLE2 header.
_XLSX_MAGIC = b"PK\x03\x04"
_XLS_MAGIC = b"\xd0\xcf\x11\xe0"


def check_upload_size(contents: bytes) -> None:
    if len(contents) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File is larger than {settings.MAX_UPLOAD_MB} MB.")


def validate_upload(contents: bytes, filename: str) -> None:
    """Reject empty, oversized, or mislabelled files before parsing."""
    if not contents:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    check_upload_size(contents)
    name = (filename or "").lower()
    if not name.endswith(ALLOWED_EXTENSIONS):
        raise HTTPException(status_code=400, detail="Upload a .csv or .xlsx file.")
    if name.endswith(".xlsx") and not contents.startswith(_XLSX_MAGIC):
        raise HTTPException(status_code=400, detail="This file isn't a valid Excel (.xlsx) workbook.")
    if name.endswith(".xls") and not contents.startswith(_XLS_MAGIC):
        raise HTTPException(status_code=400, detail="This file isn't a valid Excel (.xls) workbook.")
    if name.endswith(".csv") and b"\x00" in contents[:4096]:
        raise HTTPException(status_code=400, detail="This doesn't look like a text CSV file.")


def check_row_count(n: int) -> None:
    if n > settings.MAX_UPLOAD_ROWS:
        raise HTTPException(status_code=413,
                            detail=f"File has {n:,} rows; the limit is {settings.MAX_UPLOAD_ROWS:,}. Split it into smaller files.")
