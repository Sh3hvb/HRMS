"""Excel in and out."""
import csv
import io
from datetime import date, datetime

from flask import send_file
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


class RowError(ValueError):
    pass


def sheet(wb, title, header, rows, rtl=False, first=False):
    ws = wb.active if first else wb.create_sheet()
    ws.title = title[:31]
    ws.sheet_view.rightToLeft = rtl
    ws.append(header)
    for row in rows:
        ws.append(list(row))
    for row in ws.iter_rows():
        for cell in row:
            # text typed by users must never run as a formula
            if isinstance(cell.value, str) and cell.value.startswith("="):
                cell.data_type = "s"
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E79")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for i, _ in enumerate(header, 1):
        width = max((len(str(c.value or "")) for c in ws[get_column_letter(i)]), default=10)
        ws.column_dimensions[get_column_letter(i)].width = min(40, max(11, width + 2))
    ws.freeze_panes = "A2"
    return ws


def send(wb, name):
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name=name,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def simple(name, header, rows, rtl=False):
    wb = Workbook()
    sheet(wb, "Sheet1", header, rows, rtl, first=True)
    return send(wb, name)


def read_rows(file_storage, columns):
    """Read the first sheet of an upload. columns = [(key, english, arabic, required)].

    Returns [(row_number, {key: raw value})].
    """
    name = (file_storage.filename or "").lower()
    if name.endswith(".csv"):
        data = list(csv.reader(io.StringIO(file_storage.read().decode("utf-8-sig", "replace"))))
    elif name.endswith((".xlsx", ".xlsm")):
        wb = load_workbook(io.BytesIO(file_storage.read()), read_only=True, data_only=True)
        data = [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
    else:
        raise RowError("Upload an .xlsx or .csv file")
    if not data:
        raise RowError("The file is empty")

    def norm(v):
        return str(v or "").split("|")[0].strip().lower()

    lookup = {}
    for key, en, ar, _ in columns:
        for alias in (key, en, ar):
            lookup[norm(alias)] = key
    index = {}
    for i, head in enumerate(data[0]):
        parts = [p.strip().lower() for p in str(head or "").split("|")]
        for p in parts:
            if p in lookup:
                index[lookup[p]] = i
                break
    missing = [en for key, en, _, req in columns if req and key not in index]
    if missing:
        raise RowError("Missing columns: " + ", ".join(missing))
    out = []
    for n, row in enumerate(data[1:], 2):
        if not any(v not in (None, "") for v in row):
            continue
        out.append((n, {k: (row[i] if i < len(row) else None) for k, i in index.items()}))
    return out


def template(name, columns, example, rtl=False):
    header = [f"{en} | {ar}" for _, en, ar, _ in columns]
    wb = Workbook()
    sheet(wb, "Data", header, [], rtl, first=True)
    sheet(wb, "Example", header, [example], rtl)
    return send(wb, name)


def text(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip().translate(ARABIC_DIGITS)


def to_date(v):
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    s = text(v)
    if not s:
        return ""
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    raise RowError(f"Bad date: {s} (use YYYY-MM-DD or DD/MM/YYYY)")


def to_number(v):
    s = text(v).replace(",", "")
    if not s:
        return 0.0
    try:
        return float(s)
    except ValueError:
        raise RowError(f"Not a number: {s}")
