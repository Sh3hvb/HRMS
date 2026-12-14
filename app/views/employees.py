"""Employee files: data, papers, custody, letters, Excel import and export."""
import uuid
from datetime import date, timedelta
from pathlib import Path

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template, request,
                   send_from_directory, url_for)

from .. import calc, excel
from .. import db as dbm
from ..ui import F, form_page, lang, log, nm, options_from, read_form, roles, t

bp = Blueprint("employees", __name__)

DOC_TYPES = [
    ("national_id", "National ID copy"), ("birth_certificate", "Birth certificate"),
    ("qualification", "Education certificate"), ("military", "Military status certificate"),
    ("criminal_record", "Criminal record certificate"), ("work_card", "Work permit card (Ka'b Amal)"),
    ("medical_111", "Medical form 111"), ("insurance_print", "Social insurance print"),
    ("photos", "Personal photos"), ("contract", "Employment contract"),
    ("form_1", "Insurance form 1"), ("form_6", "Insurance form 6"),
    ("driving_license", "Driving licence"), ("skill_card", "Skill measurement certificate"),
    ("resignation", "Resignation letter"), ("warning", "Warning / investigation"), ("other", "Other"),
]
ALLOWED_FILES = {".pdf", ".jpg", ".jpeg", ".png", ".docx", ".doc", ".xlsx", ".webp", ".tif", ".tiff"}
CONTRACTS = [("permanent", "Permanent"), ("fixed", "Fixed term"), ("probation", "Probation"),
             ("temporary", "Temporary"), ("training", "Training")]


def tr(pairs):
    return lambda: [(k, t(v)) for k, v in pairs]


FIELDS = [
    F("code", "Employee code", required=True),
    F("device_pin", "Fingerprint ID on device", help="Leave empty if it is the same as the employee code"),
    F("name_ar", "Name (Arabic)", required=True), F("name_en", "Name (English)"),
    F("national_id", "National ID", help="14 digits. Birth date and gender are filled from it"),
    F("birth_date", "Birth date", "date"),
    F("gender", "Gender", "select", tr([("male", "Male"), ("female", "Female")])),
    F("department_id", "Department", "select", options_from("departments")),
    F("job_title", "Job title"),
    F("shift_id", "Shift", "select", options_from("shifts")),
    F("hire_date", "Hire date", "date", required=True),
    F("contract_type", "Contract type", "select", tr(CONTRACTS)),
    F("contract_end", "Contract end date", "date"), F("probation_end", "Probation end date", "date"),
    F("basic_salary", "Basic salary", "number"), F("allowances", "Fixed allowances", "number"),
    F("insured", "Socially insured", "checkbox", default=1),
    F("insurance_no", "Insurance number"),
    F("insurance_wage", "Insurable wage", "number", help="0 = use salary, within the legal limits"),
    F("bank_name", "Bank"), F("bank_account", "Bank account / IBAN"),
    F("phone", "Phone"), F("email", "Email"), F("address", "Address"),
    F("marital_status", "Marital status", "select",
      tr([("single", "Single"), ("married", "Married"), ("divorced", "Divorced"), ("widowed", "Widowed")])),
    F("military_status", "Military status", "select",
      tr([("completed", "Completed"), ("exempted", "Exempted"), ("postponed", "Postponed"),
          ("not_required", "Not required")])),
    F("education", "Education"), F("emergency_contact", "Emergency contact"),
    F("previous_service_years", "Previous service years", "number",
      help="Counts toward the 30-day annual leave after 10 years"),
    F("disability", "Person with a disability (45 days leave)", "checkbox"),
    F("attendance_exempt", "Exempt from fingerprint", "checkbox"),
    F("notes", "Notes", "textarea"),
]


def from_national_id(nid):
    """Egyptian national ID: century, yymmdd, ..., 13th digit odd = male."""
    if len(nid) != 14 or not nid.isdigit() or nid[0] not in "23":
        return None, None
    try:
        born = date((1900 if nid[0] == "2" else 2000) + int(nid[1:3]), int(nid[3:5]), int(nid[5:7]))
    except ValueError:
        return None, None
    return born.isoformat(), "male" if int(nid[12]) % 2 else "female"


def clean_employee(db, data, emp_id=0):
    """Fill derived values and check uniqueness. Returns a list of errors."""
    errors = []
    if data.get("national_id"):
        born, gender = from_national_id(data["national_id"])
        if not born:
            errors.append(t("National ID must be 14 valid digits"))
        else:
            data["birth_date"], data["gender"] = data.get("birth_date") or born, data.get("gender") or gender
    for k in ("department_id", "shift_id"):
        data[k] = data.get(k) or None
    pin = data.get("device_pin") or data.get("code")
    for r in db.execute("SELECT * FROM employees WHERE id<>?", (emp_id,)):
        if r["code"] == data.get("code"):
            errors.append(t("Employee code {code} is already used", code=data["code"]))
        elif calc.pin_of(r) == pin:
            errors.append(t("Fingerprint ID {pin} belongs to another employee", pin=pin))
        if data.get("national_id") and r["national_id"] == data["national_id"]:
            errors.append(t("National ID already registered for code {code}", code=r["code"]))
    return errors


def get_employee(emp_id):
    emp = dbm.get_db().execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    if not emp:
        abort(404)
    return emp


def missing_docs(db, cfg, emp):
    have = {r["doc_type"] for r in db.execute("SELECT doc_type FROM documents WHERE employee_id=?", (emp["id"],))}
    need = [d for d in cfg["required_docs"].split(",") if d]
    if emp["gender"] == "female" and "military" in need:
        need.remove("military")
    names = dict(DOC_TYPES)
    return [t(names.get(d, d)) for d in need if d not in have]


@bp.route("/employees")
def index():
    db = dbm.get_db()
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "active")
    dept = request.args.get("dept", "")
    sql, args = "SELECT * FROM employees WHERE 1=1", []
    if status in ("active", "terminated"):
        sql += " AND status=?"
        args.append(status)
    if dept:
        sql += " AND department_id=?"
        args.append(dept)
    if q:
        sql += " AND (code LIKE ? OR name_ar LIKE ? OR name_en LIKE ? OR national_id LIKE ? OR phone LIKE ?)"
        args += [f"%{q}%"] * 5
    rows = db.execute(sql + " ORDER BY code", args).fetchall()
    page = max(1, request.args.get("page", 1, type=int))
    pages = max(1, (len(rows) + 49) // 50)
    depts = {r["id"]: r for r in db.execute("SELECT * FROM departments")}
    return render_template("employees.html", rows=rows[(page - 1) * 50:page * 50], total=len(rows), page=page,
                           pages=pages, depts=depts, q=q, status=status, dept=dept)


@bp.route("/employees/<int:emp_id>/edit", methods=["GET", "POST"])
@roles("hr")
def edit(emp_id):
    db = dbm.get_db()
    emp = get_employee(emp_id) if emp_id else None
    values = dict(emp) if emp else {"insured": 1, "hire_date": date.today().isoformat()}
    if request.method == "POST":
        data, errors = read_form(FIELDS)
        errors += clean_employee(db, data, emp_id)
        values = data
        if not errors:
            if emp:
                dbm.update(db, "employees", emp_id, data)
                new_id = emp_id
                changed = [k for k in data if str(data[k] or "") != str(emp[k] or "")]
                log("edit employee", f"{data['code']}: " + ", ".join(
                    f"{k} {emp[k]}→{data[k]}" for k in changed))
            else:
                new_id = dbm.insert(db, "employees", data)
                log("add employee", data["code"])
            db.commit()
            flash(t("Saved"))
            return redirect(url_for(".profile", emp_id=new_id))
        for e in errors:
            flash(e, "error")
    return form_page("Edit employee" if emp else "Add employee", FIELDS, values,
                     back=url_for(".profile", emp_id=emp_id) if emp else url_for(".index"))


@bp.route("/employees/<int:emp_id>")
def profile(emp_id):
    db = dbm.get_db()
    emp = get_employee(emp_id)
    cfg = dbm.settings(db)
    year = date.today().year
    hr = g.user["role"] in ("admin", "hr")
    info = []
    for f in FIELDS:
        v = emp[f.name]
        if f.type == "select":
            v = dict(f.choices()).get(str(v), "") if v else ""
        elif f.type == "checkbox":
            v = t("Yes") if v else t("No")
        elif f.type == "number":
            v = f"{v or 0:,.2f}"
        info.append((t(f.label), v if v not in (None, "") else "—"))
    q = lambda sql: db.execute(sql, (emp_id,)).fetchall()
    return render_template(
        "profile.html", emp=emp, info=info, hr=hr,
        balance=calc.leave_balance(db, emp, year), year=year,
        docs=q("SELECT * FROM documents WHERE employee_id=? ORDER BY id DESC") if hr else [],
        missing=missing_docs(db, cfg, emp) if hr else [],
        doc_types=[(k, t(v)) for k, v in DOC_TYPES], doc_names={k: t(v) for k, v in DOC_TYPES},
        custody=q("SELECT * FROM custody WHERE employee_id=? ORDER BY id DESC"),
        leaves=q("SELECT l.*, t.name_en, t.name_ar FROM leaves l JOIN leave_types t ON t.id=l.type_id"
                 " WHERE employee_id=? ORDER BY start DESC LIMIT 15"),
        entries=q("SELECT * FROM entries WHERE employee_id=? AND status='active' ORDER BY date DESC LIMIT 15"),
        today=date.today().isoformat())


@bp.route("/employees/<int:emp_id>/documents", methods=["POST"])
@roles("hr")
def upload(emp_id):
    db = dbm.get_db()
    emp = get_employee(emp_id)
    file = request.files.get("file")
    doc_type = request.form.get("doc_type", "")
    suffix = Path(file.filename).suffix.lower() if file and file.filename else ""
    stored = ""
    if doc_type not in dict(DOC_TYPES):
        abort(400)
    if file and file.filename:
        if suffix not in ALLOWED_FILES:
            flash(t("File type not allowed. Use PDF, an image or Office file."), "error")
            return redirect(url_for(".profile", emp_id=emp_id))
        stored = uuid.uuid4().hex + suffix
        file.save(Path(current_app.config["DATA_DIR"]) / "uploads" / stored)
    try:
        expiry = excel.to_date(request.form.get("expiry", ""))
    except excel.RowError as exc:
        flash(str(exc), "error")
        expiry = ""
    dbm.insert(db, "documents", {
        "employee_id": emp_id, "doc_type": doc_type, "filename": file.filename if stored else "",
        "stored": stored, "expiry": expiry, "note": request.form.get("note", "").strip(),
        "uploaded_at": dbm.now(), "uploaded_by": g.user["username"]})
    log("add document", f"{emp['code']} {doc_type}")
    db.commit()
    flash(t("Saved"))
    return redirect(url_for(".profile", emp_id=emp_id))


@bp.route("/documents/<int:doc_id>")
@roles("hr")
def download(doc_id):
    doc = dbm.get_db().execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
    if not doc or not doc["stored"]:
        abort(404)
    return send_from_directory(Path(current_app.config["DATA_DIR"]) / "uploads", doc["stored"],
                               as_attachment=True, download_name=doc["filename"])


@bp.route("/documents/<int:doc_id>/delete", methods=["POST"])
@roles("hr")
def delete_doc(doc_id):
    db = dbm.get_db()
    doc = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
    if not doc:
        abort(404)
    if doc["stored"]:
        (Path(current_app.config["DATA_DIR"]) / "uploads" / doc["stored"]).unlink(missing_ok=True)
    db.execute("DELETE FROM documents WHERE id=?", (doc_id,))
    log("delete document", f"{doc['employee_id']} {doc['doc_type']}")
    db.commit()
    return redirect(url_for(".profile", emp_id=doc["employee_id"]))


@bp.route("/employees/<int:emp_id>/custody", methods=["POST"])
@roles("hr")
def add_custody(emp_id):
    db = dbm.get_db()
    get_employee(emp_id)
    item = request.form.get("item", "").strip()
    if item:
        dbm.insert(db, "custody", {"employee_id": emp_id, "item": item,
                                   "serial": request.form.get("serial", "").strip(),
                                   "given": date.today().isoformat(), "returned": "",
                                   "note": request.form.get("note", "").strip()})
        log("add custody", f"{emp_id} {item}")
        db.commit()
    return redirect(url_for(".profile", emp_id=emp_id))


@bp.route("/custody/<int:row_id>/return", methods=["POST"])
@roles("hr")
def return_custody(row_id):
    db = dbm.get_db()
    row = db.execute("SELECT * FROM custody WHERE id=?", (row_id,)).fetchone()
    if not row:
        abort(404)
    dbm.update(db, "custody", row_id, {"returned": date.today().isoformat()})
    log("return custody", f"{row['employee_id']} {row['item']}")
    db.commit()
    return redirect(url_for(".profile", emp_id=row["employee_id"]))


@bp.route("/employees/<int:emp_id>/terminate", methods=["GET", "POST"])
@roles("hr")
def terminate(emp_id):
    db = dbm.get_db()
    emp = get_employee(emp_id)
    fields = [F("termination_date", "Last working day", "date", required=True),
              F("termination_reason", "Reason", "select", tr([
                  ("resignation", "Resignation"), ("contract_end", "End of contract"),
                  ("dismissal", "Dismissal"), ("retirement", "Retirement"), ("death", "Death"),
                  ("other", "Other")]), required=True)]
    if emp["status"] == "terminated":
        dbm.update(db, "employees", emp_id, {"status": "active", "termination_date": "", "termination_reason": ""})
        log("rehire", emp["code"])
        db.commit()
        flash(t("Employee is active again"))
        return redirect(url_for(".profile", emp_id=emp_id))
    values = {"termination_date": date.today().isoformat()}
    if request.method == "POST":
        data, errors = read_form(fields)
        values = data
        if not errors:
            data["status"] = "terminated"
            dbm.update(db, "employees", emp_id, data)
            log("terminate", f"{emp['code']} {data['termination_date']}")
            db.commit()
            held = db.execute("SELECT COUNT(*) FROM custody WHERE employee_id=? AND returned=''",
                              (emp_id,)).fetchone()[0]
            if held:
                flash(t("Reminder: {n} custody item(s) not returned yet", n=held), "error")
            flash(t("Saved"))
            return redirect(url_for(".profile", emp_id=emp_id))
        for e in errors:
            flash(e, "error")
    return form_page("End of service", fields, values, back=url_for(".profile", emp_id=emp_id),
                     note=f"{emp['code']} - {nm(emp)}")


@bp.route("/employees/<int:emp_id>/letter/<kind>")
@roles("hr")
def letter(emp_id, kind):
    if kind not in ("salary", "experience", "warning"):
        abort(404)
    db = dbm.get_db()
    emp = get_employee(emp_id)
    cfg = dbm.settings(db)
    warning = db.execute("SELECT * FROM entries WHERE employee_id=? AND category='penalty' AND status='active'"
                         " ORDER BY date DESC, id DESC", (emp_id,)).fetchone()
    log("print letter", f"{emp['code']} {kind}")
    db.commit()
    return render_template("letter.html", emp=emp, kind=kind, cfg=cfg, warning=warning,
                           ar=lang() == "ar", today=date.today().isoformat())


COLUMNS = [
    ("code", "Code", "الكود", True), ("device_pin", "Fingerprint ID", "رقم البصمة", False),
    ("name_ar", "Name Arabic", "الاسم", True), ("name_en", "Name English", "الاسم بالإنجليزية", False),
    ("national_id", "National ID", "الرقم القومي", False),
    ("department", "Department", "القسم", False), ("job_title", "Job title", "الوظيفة", False),
    ("shift", "Shift", "الوردية", False), ("hire_date", "Hire date", "تاريخ التعيين", True),
    ("basic_salary", "Basic salary", "المرتب الأساسي", False),
    ("allowances", "Allowances", "البدلات", False),
    ("insurance_no", "Insurance number", "الرقم التأميني", False),
    ("insurance_wage", "Insurable wage", "الأجر التأميني", False),
    ("contract_end", "Contract end", "نهاية العقد", False), ("phone", "Phone", "الموبايل", False),
    ("address", "Address", "العنوان", False), ("bank_account", "Bank account", "رقم الحساب", False),
]


@bp.route("/employees/template")
@roles("hr")
def template():
    return excel.template("employees_template.xlsx", COLUMNS, [
        "EMP-001", "EMP-001", "موظف تجريبي", "Example employee", "", "", "", "",
        "2000-01-01", 0, 0, "", 0, "", "", "", ""], lang() == "ar")


@bp.route("/employees/import", methods=["GET", "POST"])
@roles("hr")
def import_():
    errors, done = [], None
    if request.method == "POST":
        db = dbm.get_db()
        try:
            rows = excel.read_rows(request.files["file"], COLUMNS)
        except Exception as exc:
            rows, errors = [], [str(exc)]
        lookup = {}
        for table in ("departments", "shifts"):
            lookup[table] = {}
            for r in db.execute(f"SELECT * FROM {table}"):
                for n in (r["name_en"], r["name_ar"]):
                    if n:
                        lookup[table][n.strip().lower()] = r["id"]
        added = updated = 0
        for line, row in rows:
            try:
                data = {}
                for key, value in row.items():
                    if key in ("hire_date", "contract_end"):
                        data[key] = excel.to_date(value)
                    elif key in ("basic_salary", "allowances", "insurance_wage"):
                        if excel.text(value):
                            data[key] = excel.to_number(value)
                    elif key in ("department", "shift"):
                        name = excel.text(value)
                        if name:
                            found = lookup[key + "s"].get(name.lower())
                            if not found:
                                raise excel.RowError(f"Unknown {key}: {name}")
                            data[key + "_id"] = found
                    else:
                        data[key] = excel.text(value)
                        if key == "phone" and len(data[key]) == 10 and data[key].startswith("1"):
                            data[key] = "0" + data[key]
                if not data.get("code") or not data.get("name_ar") or not data.get("hire_date"):
                    raise excel.RowError("Code, Arabic name and hire date are required")
                old = db.execute("SELECT * FROM employees WHERE code=?", (data["code"],)).fetchone()
                # empty cells never wipe data that is already saved
                merged = dict(old) if old else {"insured": 1}
                merged.update({k: v for k, v in data.items() if v not in ("", None)})
                merged.pop("id", None)
                problems = clean_employee(db, merged, old["id"] if old else 0)
                if problems:
                    raise excel.RowError("; ".join(problems))
                if old:
                    dbm.update(db, "employees", old["id"], merged)
                    updated += 1
                else:
                    dbm.insert(db, "employees", merged)
                    added += 1
            except excel.RowError as exc:
                errors.append(f"{t('Row')} {line}: {exc}")
        if errors:
            db.rollback()
        else:
            log("import employees", f"added {added}, updated {updated}")
            db.commit()
            done = t("Added {a}, updated {u}", a=added, u=updated)
    return render_template("import.html", title="Import employees", errors=errors, done=done,
                           template_url=url_for(".template"), back=url_for(".index"),
                           help="Existing codes are updated; new codes are added. If any row has an error, nothing is saved.")


@bp.route("/employees/export")
@roles("hr", "finance")
def export():
    db = dbm.get_db()
    depts = {r["id"]: nm(r) for r in db.execute("SELECT * FROM departments")}
    shifts = {r["id"]: nm(r) for r in db.execute("SELECT * FROM shifts")}
    header = [(ar if lang() == "ar" else en) for _, en, ar, _ in COLUMNS] + [t("Status")]
    rows = []
    for e in db.execute("SELECT * FROM employees ORDER BY code"):
        row = []
        for key, *_ in COLUMNS:
            if key == "department":
                row.append(depts.get(e["department_id"], ""))
            elif key == "shift":
                row.append(shifts.get(e["shift_id"], ""))
            else:
                row.append(e[key])
        rows.append(row + [t("Active") if e["status"] == "active" else t("Terminated")])
    log("export employees")
    db.commit()
    return excel.simple("employees.xlsx", header, rows, lang() == "ar")
