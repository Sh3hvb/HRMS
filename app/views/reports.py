"""Reports: absence analysis, missing papers, joiners and leavers."""
from collections import Counter
from datetime import date

from flask import Blueprint, render_template, request, url_for
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference

from .. import excel
from .. import db as dbm
from ..ui import lang, nm, roles, t
from .attendance import arg_month, month_data
from .employees import missing_docs

bp = Blueprint("reports", __name__)


def analyse(db, month):
    _, start, end, data = month_data(db, month)
    headcount = len(data)
    by_day, unexcused_day, by_dept = Counter(), Counter(), Counter()
    people = []
    depts = {r["id"]: nm(r) for r in db.execute("SELECT * FROM departments")}
    working = set()
    for emp, days, s in data:
        absent = 0
        for r in days:
            if r["status"] in ("present", "absent"):
                working.add(r["date"])
            unpaid = r["status"] == "leave" and r["leave"]["paid_percent"] == 0
            casual_or_other = r["status"] == "leave" and r["leave"]["type_code"] != "mission"
            if r["status"] == "absent" or casual_or_other or unpaid:
                by_day[r["date"]] += 1
                absent += 1
                by_dept[depts.get(emp["department_id"], "—")] += 1
            if r["status"] == "absent":
                unexcused_day[r["date"]] += 1
        people.append({"code": emp["code"], "name": nm(emp), "dept": depts.get(emp["department_id"], "—"),
                       "absences": absent, "unexcused": s["absent"], "late_count": s["late_count"],
                       "late": s["late"]})
    total, unexcused = sum(by_day.values()), sum(unexcused_day.values())
    pct = lambda a, b: round(100 * a / b, 2) if b else 0
    daily = [{"date": d.isoformat(), "label": d.strftime("%d/%m"), "value": by_day[d],
              "unexcused": unexcused_day[d], "pct": pct(by_day[d], headcount)} for d in sorted(working)]
    return {
        "month": month, "start": start, "end": end, "headcount": headcount, "total": total,
        "unexcused": unexcused, "working_days": len(working), "daily": daily,
        "avg_daily": round(total / len(working), 1) if working else 0,
        "rate": pct(total, headcount * len(working)), "unexcused_share": pct(unexcused, total),
        "depts": by_dept.most_common(),
        "top_absent": sorted([p for p in people if p["absences"]], key=lambda p: -p["absences"])[:20],
        "top_late": sorted([p for p in people if p["late_count"]], key=lambda p: (-p["late_count"], -p["late"]))[:20],
        "late_and_absent": [p for p in people if p["late_count"] >= 3 and p["unexcused"]],
    }


@bp.route("/reports")
@roles("hr")
def index():
    db = dbm.get_db()
    a = analyse(db, arg_month())
    if request.args.get("export"):
        return workbook(a)
    return render_template("reports.html", a=a)


def workbook(a):
    rtl = lang() == "ar"
    wb = Workbook()
    excel.sheet(wb, t("Summary"), [t("Measure"), t("Value")], [
        [t("Factory headcount"), a["headcount"]], [t("Working days"), a["working_days"]],
        [t("Total absences"), a["total"]], [t("Average absences per day"), a["avg_daily"]],
        [t("Absence rate of headcount %"), a["rate"]], [t("Absences without permission"), a["unexcused"]],
        [t("Without permission, share of total absences %"), a["unexcused_share"]],
    ], rtl, first=True)
    ws = excel.sheet(wb, t("Daily"), [t("Date"), t("Absences"), t("Without permission"),
                                      t("Absence rate of headcount %")],
                     [[d["date"], d["value"], d["unexcused"], d["pct"]] for d in a["daily"]], rtl)

    def chart(cls, title, sheet, col_from, col_to, rows, anchor):
        if not rows:
            return
        c = cls()
        c.title, c.width, c.height = title, 24, 9
        c.add_data(Reference(sheet, min_col=col_from, max_col=col_to, min_row=1, max_row=rows + 1),
                   titles_from_data=True)
        c.set_categories(Reference(sheet, min_col=1, min_row=2, max_row=rows + 1))
        c.x_axis.delete, c.y_axis.delete = False, False
        sheet.add_chart(c, anchor)

    n = len(a["daily"])
    chart(BarChart, t("Daily absences"), ws, 2, 3, n, "F2")
    chart(LineChart, t("Absence rate of headcount %"), ws, 4, 4, n, "F22")
    wd = excel.sheet(wb, t("Departments"), [t("Department"), t("Absences")], a["depts"], rtl)
    chart(BarChart, t("Absences by department"), wd, 2, 2, len(a["depts"]), "D2")
    excel.sheet(wb, t("Most absent"), [t("Code"), t("Name"), t("Department"), t("Absences"), t("Without permission")],
                [[p["code"], p["name"], p["dept"], p["absences"], p["unexcused"]] for p in a["top_absent"]], rtl)
    excel.sheet(wb, t("Late"), [t("Code"), t("Name"), t("Department"), t("Times late"), t("Late (min)")],
                [[p["code"], p["name"], p["dept"], p["late_count"], p["late"]] for p in a["top_late"]], rtl)
    return excel.send(wb, f"absence_analysis_{a['month']}.xlsx")


@bp.route("/reports/missing-papers")
@roles("hr")
def papers():
    db = dbm.get_db()
    cfg = dbm.settings(db)
    rows = []
    for e in db.execute("SELECT * FROM employees WHERE status='active' ORDER BY code").fetchall():
        missing = missing_docs(db, cfg, e)
        if missing:
            rows.append([e["code"], nm(e), len(missing), "، ".join(missing) if lang() == "ar" else ", ".join(missing)])
    headers = ["Code", "Name", "Count", "Missing papers"]
    if request.args.get("export"):
        return excel.simple("missing_papers.xlsx", [t(h) for h in headers], rows, lang() == "ar")
    return render_template("list.html", title="Missing papers", headers=headers, items=[{"cells": r} for r in rows],
                           actions=[("Export to Excel", url_for(".papers", export=1))])


@bp.route("/reports/turnover")
@roles("hr")
def turnover():
    db = dbm.get_db()
    year = request.args.get("year", date.today().year, type=int)
    emps = db.execute("SELECT * FROM employees").fetchall()
    items = []
    for m in range(1, 13):
        key = f"{year}-{m:02d}"
        if key > date.today().strftime("%Y-%m"):
            break
        joined = sum(1 for e in emps if (e["hire_date"] or "").startswith(key))
        left = sum(1 for e in emps if e["status"] == "terminated" and (e["termination_date"] or "").startswith(key))
        head = sum(1 for e in emps if (e["hire_date"] or "") <= key + "-31"
                   and not (e["status"] == "terminated" and (e["termination_date"] or "") <= key + "-31"))
        items.append({"cells": [key, joined, left, head, f"{100 * left / head:.1f}%" if head else "—"]})
    return render_template("list.html", title="Joiners and leavers", items=items, note=str(year),
                           headers=["Month", "Joined", "Left", "Headcount at month end", "Turnover %"],
                           actions=[(str(year - 1), url_for(".turnover", year=year - 1))])
