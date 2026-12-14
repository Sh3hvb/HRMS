"""Attendance: daily and monthly views, manual punches, file import and fingerprint devices."""
from datetime import date, datetime

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for

from .. import calc, excel, zk
from .. import db as dbm
from ..ui import F, crud, employee_options, form_page, lang, log, nm, read_form, roles, t
from .leaves import warn_if_closed

bp = Blueprint("attendance", __name__)

STATUS = {"present": "Present", "absent": "Absent", "leave": "Leave", "holiday": "Holiday", "rest": "Rest day",
          "nodata": "No data", "future": "Not yet", "out": "—"}


def arg_date(name="date"):
    try:
        return date.fromisoformat(request.args.get(name, ""))
    except ValueError:
        return date.today()


def arg_month():
    m = request.args.get("month", "")
    try:
        datetime.strptime(m, "%Y-%m")
        return m
    except ValueError:
        return date.today().strftime("%Y-%m")


def employees_in(db, start, end, dept=""):
    sql = ("SELECT * FROM employees WHERE (hire_date IS NULL OR hire_date='' OR hire_date<=?)"
           " AND (status='active' OR termination_date>=?)")
    args = [end.isoformat(), start.isoformat()]
    if dept:
        sql += " AND department_id=?"
        args.append(dept)
    return db.execute(sql + " ORDER BY code", args).fetchall()


def departments(db):
    return [(str(r["id"]), nm(r)) for r in db.execute("SELECT * FROM departments")]


@bp.route("/attendance")
@roles("hr")
def daily():
    db = dbm.get_db()
    cfg = dbm.settings(db)
    d = arg_date()
    dept = request.args.get("dept", "")
    cal = calc.Calendar(db, cfg, d, d)
    rows, counts = [], {}
    for e in employees_in(db, d, d, dept):
        r = cal.day(e, d)
        if r["status"] == "out":
            continue
        counts[r["status"]] = counts.get(r["status"], 0) + 1
        rows.append((e, r))
    only = request.args.get("only", "")
    if only == "late":
        rows = [x for x in rows if x[1]["late"]]
    elif only == "missing":
        rows = [x for x in rows if x[1]["missing"]]
    elif only:
        rows = [x for x in rows if x[1]["status"] == only]
    if request.args.get("export"):
        return excel.simple(f"attendance_{d}.xlsx",
                            [t(h) for h in ("Code", "Name", "Status", "In", "Out", "Late (min)", "Early (min)")],
                            [[e["code"], nm(e), t(STATUS[r["status"]]),
                              r["in"].strftime("%H:%M") if r["in"] else "",
                              r["out"].strftime("%H:%M") if r["out"] else "", r["late"], r["early"]]
                             for e, r in rows], lang() == "ar")
    return render_template("daily.html", rows=rows, counts=counts, day=d.isoformat(), status=STATUS,
                           depts=departments(db), dept=dept, only=only)


def month_data(db, month, dept=""):
    cfg = dbm.settings(db)
    start, end = calc.period(month, cfg["payroll_start_day"])
    cal = calc.Calendar(db, cfg, start, end)
    data = [(e, *cal.month(e)) for e in employees_in(db, start, end, dept)]
    return cfg, start, end, data


@bp.route("/attendance/month")
@roles("hr")
def monthly():
    db = dbm.get_db()
    month, dept = arg_month(), request.args.get("dept", "")
    cfg, start, end, data = month_data(db, month, dept)
    days = list(calc.daterange(start, end))
    marks = {"present": "P", "absent": "A", "leave": "L", "holiday": "H", "rest": "R", "nodata": "?",
             "future": "", "out": ""}
    if lang() == "ar":
        marks = {"present": "ح", "absent": "غ", "leave": "إ", "holiday": "ع", "rest": "ر", "nodata": "؟",
                 "future": "", "out": ""}
    if request.args.get("export"):
        header = [t("Code"), t("Name")] + [d.strftime("%d/%m") for d in days] + [
            t(h) for h in ("Present", "Absent", "Leave", "Late (min)", "Early (min)", "Overtime (h)")]
        rows = []
        for e, recs, s in data:
            ot = round((s["ot_day"] + s["ot_night"] + s["ot_rest"] + s["ot_holiday"]) / 60, 2)
            rows.append([e["code"], nm(e)] + [marks[r["status"]] for r in recs] +
                        [s["present"], s["absent"], s["leave"], s["late"], s["early"], ot])
        return excel.simple(f"attendance_{month}.xlsx", header, rows, lang() == "ar")
    page = max(1, request.args.get("page", 1, type=int))
    pages = max(1, (len(data) + 99) // 100)
    return render_template("monthly.html", data=data[(page - 1) * 100:page * 100], days=days, marks=marks,
                           month=month, start=start, end=end, depts=departments(db), dept=dept,
                           page=page, pages=pages, auto_ot=cfg["auto_overtime"] == "1")


@bp.route("/attendance/approve-overtime", methods=["POST"])
@roles("hr")
def approve_overtime():
    """Turn the overtime measured by the device into approved entries (replaces earlier approvals)."""
    db = dbm.get_db()
    month = request.form.get("month", "")
    try:
        datetime.strptime(month, "%Y-%m")
    except ValueError:
        abort(400)
    cfg, start, end, data = month_data(db, month)
    db.execute("DELETE FROM entries WHERE category='overtime' AND source='device' AND date>=? AND date<=?",
               (start.isoformat(), end.isoformat()))
    count = 0
    for emp, recs, _ in data:
        for r in recs:
            if r["date"] >= date.today():
                continue
            for key in ("ot_day", "ot_night", "ot_rest", "ot_holiday"):
                if r[key]:
                    dbm.insert(db, "entries", {
                        "employee_id": emp["id"], "date": r["date"].isoformat(), "category": "overtime",
                        "unit": key.replace("ot_", "hours_"), "value": round(r[key] / 60, 2),
                        "reason": "", "source": "device", "status": "active",
                        "created_by": g.user["username"], "created_at": dbm.now()})
                    count += 1
    log("approve overtime", f"{month}: {count}")
    db.commit()
    warn_if_closed(db, start.isoformat(), end.isoformat())
    flash(t("Approved {n} overtime records. Review them under Bonuses and overtime.", n=count))
    return redirect(url_for(".monthly", month=month))


@bp.route("/attendance/employee/<int:emp_id>")
@roles("hr")
def employee_month(emp_id):
    db = dbm.get_db()
    emp = db.execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone() or abort(404)
    cfg = dbm.settings(db)
    month = arg_month()
    start, end = calc.period(month, cfg["payroll_start_day"])
    days, summary = calc.Calendar(db, cfg, start, end).month(emp)
    return render_template("employee_month.html", emp=emp, days=days, summary=summary, month=month,
                           status=STATUS)


@bp.route("/attendance/punch", methods=["GET", "POST"])
@roles("hr")
def punch():
    db = dbm.get_db()
    fields = [F("employee_id", "Employee", "select", employee_options(), required=True),
              F("date", "Date", "date", required=True),
              F("time_in", "Time in", "time"), F("time_out", "Time out", "time"),
              F("note", "Reason", required=True)]
    values = {"date": arg_date().isoformat(), "employee_id": request.args.get("employee_id", "")}
    if request.method == "POST":
        data, errors = read_form(fields)
        values = data
        if not errors and not (data["time_in"] or data["time_out"]):
            errors.append(t("Enter a time in or a time out"))
        stamps = []
        if not errors:
            for k in ("time_in", "time_out"):
                if data[k]:
                    try:
                        stamps.append(datetime.strptime(f"{data['date']} {data[k]}", "%Y-%m-%d %H:%M"))
                    except ValueError:
                        errors.append(t("Invalid time"))
        if not errors:
            emp = db.execute("SELECT * FROM employees WHERE id=?", (data["employee_id"],)).fetchone()
            if len(stamps) == 2 and stamps[1] <= stamps[0]:  # night shift: leaves next morning
                from datetime import timedelta
                stamps[1] += timedelta(days=1)
            for ts in stamps:
                zk.add_punch(db, calc.pin_of(emp), ts, "manual", note=f"{g.user['username']}: {data['note']}")
            log("manual punch", f"{emp['code']} {data['date']} {data['note']}")
            db.commit()
            flash(t("Saved"))
            return redirect(url_for(".daily", date=data["date"]))
        for e in errors:
            flash(e, "error")
    return form_page("Manual attendance", fields, values, back=url_for(".daily"))


@bp.route("/attendance/import", methods=["GET", "POST"])
@roles("hr")
def import_():
    errors, done = [], None
    if request.method == "POST":
        db = dbm.get_db()
        file = request.files.get("file")
        new = total = 0
        try:
            if file.filename.lower().endswith((".dat", ".txt")):
                for pin, ts in zk.parse_attlog(file.read().decode("utf-8", "replace")):
                    total += 1
                    new += zk.add_punch(db, pin, ts, "file")
                if not total:
                    raise excel.RowError("No punches found in this file")
            else:
                columns = [("pin", "Fingerprint ID", "رقم البصمة", True), ("date", "Date", "التاريخ", True),
                           ("in", "Time in", "حضور", False), ("out", "Time out", "انصراف", False)]
                for line, row in excel.read_rows(file, columns):
                    try:
                        day = excel.to_date(row.get("date"))
                        for k in ("in", "out"):
                            v = row.get(k)
                            if hasattr(v, "hour"):
                                v = f"{v.hour:02d}:{v.minute:02d}"
                            v = excel.text(v)[:5]
                            if v:
                                ts = datetime.strptime(f"{day} {v}", "%Y-%m-%d %H:%M")
                                total += 1
                                new += zk.add_punch(db, excel.text(row.get("pin")), ts, "file")
                    except ValueError as exc:
                        errors.append(f"{t('Row')} {line}: {exc}")
        except Exception as exc:
            errors.append(str(exc))
        if errors:
            db.rollback()
        else:
            log("import attendance", f"{new}/{total}")
            db.commit()
            done = t("Imported {new} new punches out of {total}", new=new, total=total)
    return render_template("import.html", title="Import attendance", errors=errors, done=done,
                           template_url=url_for(".template"), back=url_for(".daily"), accept=".dat,.txt,.xlsx,.csv",
                           help="Upload the attlog.dat file exported from the device by USB, or an Excel sheet.")


@bp.route("/attendance/template")
@roles("hr")
def template():
    columns = [("pin", "Fingerprint ID", "رقم البصمة", True), ("date", "Date", "التاريخ", True),
               ("in", "Time in", "حضور", False), ("out", "Time out", "انصراف", False)]
    return excel.template("attendance_template.xlsx", columns, ["1001", "2026-12-01", "08:02", "16:05"],
                          lang() == "ar")


# ------------------------------------------------------------ devices

crud(bp, "devices", "device", "devices", [
    F("name", "Device name", required=True),
    F("mode", "Connection", "select", lambda: [("pull", t("This server reads the device (LAN)")),
                                               ("push", t("Device sends to this server (ADMS / cloud)"))],
      required=True, default="pull"),
    F("ip", "Device IP address", help="LAN mode only, e.g. 192.168.1.201"),
    F("port", "Port", "number", default=4370), F("password", "Comm key", default="0"),
    F("udp", "Use UDP (old devices)", "checkbox"),
    F("serial", "Serial number", help="Required for ADMS mode"),
    F("enabled", "Enabled", "checkbox", default=1),
], [("Device name", lambda r: r["name"]), ("Device IP address", lambda r: r["ip"] if r["mode"] == "pull" else r["serial"]),
    ("Last sync", lambda r: r["last_sync"] or "—"), ("Last error", lambda r: r["last_error"] or "—")],
    ("admin",), "Fingerprint devices", "id")


@bp.route("/devices/sync", methods=["POST"])
@roles("hr")
def sync():
    results = zk.sync_all(current_app.config["DB_PATH"])
    if not results:
        flash(t("No LAN device is enabled. Add one under Fingerprint devices."), "error")
    for name, ok, message in results:
        if ok:
            flash(f"{name}: {t('new / total punches')} {message}")
        else:
            flash(f"{name}: {t('connection failed')} — {message}", "error")
    return redirect(url_for(".daily"))


@bp.route("/devices/users")
@roles("hr")
def users():
    """Compare people enrolled on the devices with the employee list."""
    db = dbm.get_db()
    pins = {calc.pin_of(e): e for e in db.execute("SELECT * FROM employees")}
    found, failures = {}, []
    for dev in db.execute("SELECT * FROM devices WHERE enabled=1 AND mode='pull'"):
        try:
            for pin, name in zk.device_users(dev):
                found[pin] = name
        except Exception as exc:
            failures.append(f"{dev['name']}: {exc}")
    for r in db.execute("SELECT DISTINCT pin FROM punches"):
        found.setdefault(r["pin"], "")
    for f in failures:
        flash(f, "error")
    order = lambda p: (p in pins, len(p), p)
    items = [{"cells": [p, found[p] or "—", nm(pins[p]) if p in pins else t("Not linked to any employee")]}
             for p in sorted(found, key=order)]
    return render_template("list.html", title="Fingerprint IDs", items=items,
                           headers=["Fingerprint ID", "Name on device", "Employee"])


# ADMS / push protocol used by ZKTeco devices that send data themselves

def _device():
    serial = request.args.get("SN", "")
    if not serial:
        return None
    return dbm.get_db().execute("SELECT * FROM devices WHERE mode='push' AND enabled=1 AND serial=?",
                                (serial,)).fetchone()


def plain(body, status=200):
    return body, status, {"Content-Type": "text/plain"}


@bp.route("/iclock/cdata", methods=["GET", "POST"])
def iclock_cdata():
    device = _device()
    if not device:
        return plain("UNKNOWN DEVICE", 403)
    db = dbm.get_db()
    if request.method == "GET":
        return plain("\n".join([
            f"GET OPTION FROM: {device['serial']}", "ATTLOGStamp=None", "OPERLOGStamp=9999",
            "ErrorDelay=30", "Delay=10", "TransTimes=00:00;12:00", "TransInterval=1",
            "TransFlag=1000000000", "Realtime=1", "Encrypt=0"]) + "\n")
    count = 0
    if request.args.get("table", "").upper() == "ATTLOG":
        for pin, ts in zk.parse_attlog(request.get_data(as_text=True)):
            zk.add_punch(db, pin, ts, "push", device["id"])
            count += 1
    dbm.update(db, "devices", device["id"], {"last_sync": dbm.now(), "last_error": ""})
    db.commit()
    return plain(f"OK: {count}")


@bp.route("/iclock/getrequest")
@bp.route("/iclock/devicecmd", methods=["POST"])
@bp.route("/iclock/ping")
def iclock_idle():
    return plain("OK") if _device() else plain("UNKNOWN DEVICE", 403)
