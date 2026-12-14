"""Attendance, leave and payroll rules. Everything that decides money is in this file."""
import calendar
import json
from datetime import date, datetime, time, timedelta


def parse_date(s):
    return date.fromisoformat(s) if s else None


def money(x):
    return round(x + 1e-9, 2)


def num(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def period(month, start_day=1):
    """Payroll period for 'YYYY-MM'. start_day 21 means 21st of previous month to 20th of this one."""
    y, m = map(int, month.split("-"))
    start_day = max(1, min(28, int(start_day)))
    if start_day == 1:
        return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])
    py, pm = (y - 1, 12) if m == 1 else (y, m - 1)
    return date(py, pm, start_day), date(y, m, start_day - 1)


def daterange(a, b):
    while a <= b:
        yield a
        a += timedelta(days=1)


def pin_of(emp):
    return str(emp["device_pin"] or emp["code"]).strip()


def _t(s):
    h, m = s.split(":")[:2]
    return time(int(h), int(m))


def _night_minutes(a, b, night_start, night_end):
    """Minutes of [a, b] that fall in the night window."""
    total = 0.0
    day = a.date() - timedelta(days=1)
    while day <= b.date():
        ws = datetime.combine(day, night_start)
        we = datetime.combine(day + timedelta(days=1), night_end)
        total += max(0.0, (min(b, we) - max(a, ws)).total_seconds() / 60)
        day += timedelta(days=1)
    return total


def shift_boundary(shift):
    """Hours after midnight at which a new work day begins for this shift."""
    s, e = _t(shift["start"]), _t(shift["end"])
    sh, eh = s.hour + s.minute / 60, e.hour + e.minute / 60
    if eh <= sh:  # overnight: halfway between leaving and the next arrival
        return (eh + sh) / 2
    return max(0.0, min(4.0, sh - 2))


class Calendar:
    """Loads what is needed once, then evaluates any employee for a date range."""

    def __init__(self, db, cfg, start, end, today=None):
        self.cfg, self.start, self.end = cfg, start, end
        self.today = today or date.today()
        self.shifts = {r["id"]: r for r in db.execute("SELECT * FROM shifts")}
        self.default_shift = next(iter(self.shifts.values()), None) or {
            "start": "08:00", "end": "16:00", "grace": 15, "rest_days": "4"}
        self.holidays = {r["date"]: r for r in db.execute("SELECT * FROM holidays")}
        self.punches, self.data_days = {}, set()
        lo, hi = start.isoformat(), (end + timedelta(days=2)).isoformat()
        for r in db.execute("SELECT pin, ts FROM punches WHERE ts>=? AND ts<? ORDER BY ts", (lo, hi)):
            ts = datetime.fromisoformat(r["ts"])
            self.punches.setdefault(r["pin"], []).append(ts)
            self.data_days.add(ts.date())
        self.leaves = {}
        for r in db.execute("SELECT l.*, t.paid_percent, t.name_en, t.name_ar, t.code AS type_code,"
                            " t.calendar_days FROM leaves l JOIN leave_types t ON t.id=l.type_id"
                            " WHERE l.status='approved' AND l.end>=? AND l.start<=?",
                            (start.isoformat(), end.isoformat())):
            for d in daterange(max(start, parse_date(r["start"])), min(end, parse_date(r["end"]))):
                self.leaves[(r["employee_id"], d)] = r
        self.permissions = {}
        for r in db.execute("SELECT employee_id, date, value FROM entries WHERE category='permission'"
                            " AND status='active' AND date>=? AND date<=?",
                            (start.isoformat(), end.isoformat())):
            key = (r["employee_id"], parse_date(r["date"]))
            self.permissions[key] = self.permissions.get(key, 0) + r["value"] * 60

    def shift_for(self, emp):
        return self.shifts.get(emp["shift_id"]) or self.default_shift

    def employed(self, emp, d):
        hired, left = parse_date(emp["hire_date"]), parse_date(emp["termination_date"])
        return not (hired and d < hired) and not (left and d > left)

    def is_rest(self, emp, d):
        return str(d.weekday()) in str(self.shift_for(emp)["rest_days"]).split(",")

    def day(self, emp, d):
        cfg, shift = self.cfg, self.shift_for(emp)
        rec = {"date": d, "status": "", "in": None, "out": None, "worked": 0, "late": 0, "early": 0,
               "ot_day": 0, "ot_night": 0, "ot_rest": 0, "ot_holiday": 0, "missing": False,
               "leave": None, "punches": []}
        if not self.employed(emp, d):
            rec["status"] = "out"
            return rec
        boundary = timedelta(hours=shift_boundary(shift))
        ps = [p for p in self.punches.get(pin_of(emp), []) if (p - boundary).date() == d]
        rec["punches"] = ps
        start = datetime.combine(d, _t(shift["start"]))
        end = datetime.combine(d, _t(shift["end"]))
        if end <= start:
            end += timedelta(days=1)
        first = last = None
        if ps:
            if (ps[-1] - ps[0]).total_seconds() > 120:
                first, last = ps[0], ps[-1]
            else:  # one punch only: decide whether it is the arrival or the departure
                rec["missing"] = True
                if abs((ps[0] - end).total_seconds()) < abs((ps[0] - start).total_seconds()):
                    last = ps[0]
                else:
                    first = ps[0]
        rec["in"], rec["out"] = first, last
        if first and last:
            rec["worked"] = int((last - first).total_seconds() // 60)
        holiday, rest = d.isoformat() in self.holidays, self.is_rest(emp, d)
        leave = self.leaves.get((emp["id"], d))
        if holiday or rest:
            rec["status"] = "holiday" if holiday else "rest"
            if rec["worked"]:
                rec["ot_holiday" if holiday else "ot_rest"] = rec["worked"]
            if leave and leave["calendar_days"]:
                rec["status"], rec["leave"] = "leave", leave
            return rec
        if leave:
            rec["status"], rec["leave"] = "leave", leave
            return rec
        attendance_from = parse_date(cfg.get("attendance_from") or None)
        if emp["attendance_exempt"]:
            rec["status"] = "present" if d <= self.today else "future"
            return rec
        if ps:
            rec["status"] = "present"
            grace = int(shift["grace"] or 0)
            if first:
                late = int((first - start).total_seconds() // 60)
                rec["late"] = late if late > grace else 0
            if last and d < self.today:
                early = int((end - last).total_seconds() // 60)
                rec["early"] = early if early > grace else 0
            excused = self.permissions.get((emp["id"], d), 0)
            if excused:
                used = min(excused, rec["late"])
                rec["late"] -= int(used)
                rec["early"] = int(max(0, rec["early"] - (excused - used)))
            if last and last > end:
                extra = (last - end).total_seconds() / 60
                if extra >= num(cfg["min_overtime"], 30):
                    night = _night_minutes(end, last, _t(cfg["night_start"]), _t(cfg["night_end"]))
                    rec["ot_night"] = int(night)
                    rec["ot_day"] = int(extra - night)
        elif d >= self.today:
            rec["status"] = "future"
        elif (attendance_from and d < attendance_from) or d not in self.data_days:
            rec["status"] = "nodata"  # nobody at all punched: a device gap, not an absence
        else:
            rec["status"] = "absent"
        return rec

    def month(self, emp):
        days = [self.day(emp, d) for d in daterange(self.start, self.end)]
        s = {"present": 0, "absent": 0, "leave": 0, "unpaid": 0.0, "nodata": 0, "late_count": 0,
             "late": 0, "early": 0, "ot_day": 0, "ot_night": 0, "ot_rest": 0, "ot_holiday": 0, "missing": 0}
        for r in days:
            if r["status"] in ("present", "absent", "nodata"):
                s[r["status"]] += 1
            if r["status"] == "leave":
                s["leave"] += 1
                s["unpaid"] += 1 - num(r["leave"]["paid_percent"], 100) / 100
            s["late_count"] += 1 if r["late"] else 0
            s["missing"] += 1 if r["missing"] and r["date"] < self.today else 0
            for k in ("late", "early", "ot_day", "ot_night", "ot_rest", "ot_holiday"):
                s[k] += r[k]
        return days, s


# ---------------------------------------------------------------- leave

def leave_days(db, emp, leave_type, start, end):
    """Days charged for a leave: working days only, unless the type counts calendar days."""
    if leave_type["calendar_days"]:
        return (end - start).days + 1
    shift = db.execute("SELECT * FROM shifts WHERE id=?", (emp["shift_id"],)).fetchone() \
        or db.execute("SELECT * FROM shifts ORDER BY id").fetchone()
    rest = str(shift["rest_days"] if shift else "4").split(",")
    holidays = {r["date"] for r in db.execute("SELECT date FROM holidays")}
    return sum(1 for d in daterange(start, end)
               if str(d.weekday()) not in rest and d.isoformat() not in holidays)


def years_between(a, b):
    return b.year - a.year - ((b.month, b.day) < (a.month, a.day))


def annual_entitlement(emp, year):
    """Labour Law 14/2025: 15 first year, 21 after, 30 after 10 years or age 50, 45 with a disability."""
    end = date(year, 12, 31)
    hired = parse_date(emp["hire_date"])
    if hired and hired > end:
        return 0
    service = years_between(hired, end) if hired else 1
    total = service + num(emp["previous_service_years"])
    born = parse_date(emp["birth_date"])
    if emp["disability"]:
        full = 45
    elif total >= 10 or (born and years_between(born, end) >= 50):
        full = 30
    elif service >= 1:
        full = 21
    else:
        full = 15
    if hired and hired.year == year:
        return round(15 * (13 - hired.month) / 12 * 2) / 2
    return full


def leave_balance(db, emp, year):
    q = ("SELECT COALESCE(SUM(l.days),0) FROM leaves l JOIN leave_types t ON t.id=l.type_id"
         " WHERE l.employee_id=? AND l.status='approved' AND substr(l.start,1,4)=? AND ")
    used = db.execute(q + "t.uses_annual=1", (emp["id"], str(year))).fetchone()[0]
    casual = db.execute(q + "t.code='casual'", (emp["id"], str(year))).fetchone()[0]
    extra = db.execute("SELECT COALESCE(SUM(days),0) FROM leave_adjustments WHERE employee_id=? AND year=?",
                       (emp["id"], year)).fetchone()[0]
    ent = annual_entitlement(emp, year)
    return {"entitlement": ent, "adjustment": extra, "used": used, "casual": casual,
            "remaining": ent + extra - used}


# ---------------------------------------------------------------- payroll

def annual_tax(income, brackets, phase_out):
    """Progressive tax on annual taxable income. High incomes lose the lower brackets."""
    if income <= 0:
        return 0.0
    lost = sum(1 for limit in phase_out if income > limit)
    lost = min(lost, len(brackets) - 1)
    tax, low = 0.0, 0.0
    for i, (upper, rate) in enumerate(brackets):
        if i < lost:
            rate = brackets[lost][1]
        top = income if upper is None else min(income, upper)
        if top > low:
            tax += (top - low) * rate / 100
        if upper is None or income <= upper:
            break
        low = upper
    return tax


def insurance_for(db, year):
    r = db.execute("SELECT * FROM insurance_years WHERE year<=? ORDER BY year DESC", (year,)).fetchone()
    return r or db.execute("SELECT * FROM insurance_years ORDER BY year").fetchone()


def late_days(days, summary, cfg):
    rule = cfg["late_rule"]
    if rule == "minutes":
        return (summary["late"] + summary["early"]) / (num(cfg["hours_per_day"], 8) * 60)
    if rule == "tiers":
        tiers = []
        for part in cfg["late_tiers"].split(","):
            if ":" in part:
                a, b = part.split(":")
                tiers.append((num(a), num(b)))
        total = 0.0
        for r in days:
            minutes = r["late"] + r["early"]
            hit = [d for limit, d in sorted(tiers) if minutes >= limit]
            if minutes and hit:
                total += hit[-1]
        return total
    return 0.0


def payslip(cfg, ins, emp, days, summary, entries, loan_due, start, end):
    """One employee's pay for the period. Returns a flat dict (stored as the payslip)."""
    basic, allow = num(emp["basic_salary"]), num(emp["allowances"])
    period_days = (end - start).days + 1
    employed = sum(1 for r in days if r["status"] != "out")
    ratio = employed / period_days if period_days else 0
    dpm, hpd = num(cfg["days_per_month"], 30), num(cfg["hours_per_day"], 8)
    base = basic if cfg["deduction_base"] == "basic" else basic + allow
    day_rate, hour_rate = base / dpm, base / dpm / hpd
    warnings = []

    ot_hours = {"ot_day": 0.0, "ot_night": 0.0, "ot_rest": 0.0, "ot_holiday": 0.0}
    if cfg["auto_overtime"] == "1":
        for k in ot_hours:
            ot_hours[k] = summary[k] / 60
    bonus = deduction = penalty = 0.0
    warnings_count = 0
    for e in entries:
        cat, unit, value = e["category"], e["unit"], num(e["value"])
        if cat == "overtime" and not (e["source"] == "device" and cfg["auto_overtime"] == "1"):
            key = "ot_" + unit.replace("hours_", "")
            if key in ot_hours:
                ot_hours[key] += value
        elif cat == "bonus":
            bonus += value * day_rate if unit == "days" else value
        elif cat == "deduction":
            deduction += value * day_rate if unit == "days" else value
        elif cat == "penalty":
            if unit == "warning":
                warnings_count += 1
            else:  # disciplinary deductions are priced on the basic wage
                penalty += value * basic / dpm if unit == "days" else value

    cap = num(cfg["penalty_cap_days"], 5) * basic / dpm
    if cap and penalty > cap + 0.005:
        warnings.append("penalty_capped")
        penalty = cap

    salary_basic, salary_allow = basic * ratio, allow * ratio
    overtime = sum(ot_hours[k] * hour_rate * num(cfg[k]) for k in ot_hours)
    absence = summary["absent"] * num(cfg["absence_factor"], 1) * day_rate
    unpaid = summary["unpaid"] * day_rate
    late = late_days(days, summary, cfg) * day_rate
    time_cut = min(absence + unpaid + late, salary_basic + salary_allow)
    gross = max(0.0, salary_basic + salary_allow + overtime + bonus - time_cut - penalty)

    insurable = emp_ins = co_ins = health = 0.0
    if emp["insured"] and ins and employed:
        declared = num(emp["insurance_wage"]) or basic + allow
        insurable = min(max(declared, ins["min_wage"]), ins["max_wage"])
        emp_ins = insurable * ins["emp_rate"] / 100
        co_ins = insurable * ins["co_rate"] / 100
        health = insurable * num(cfg["health_rate"]) / 100
    brackets = json.loads(cfg["tax_brackets"])
    phase = json.loads(cfg["tax_phase_out"])
    taxable = max(0.0, gross - emp_ins - num(cfg["tax_exemption"]) / 12)
    tax = annual_tax(taxable * 12, brackets, phase) / 12
    martyrs = gross * num(cfg["martyrs_rate"]) / 100

    available = gross - emp_ins - tax - martyrs - health - deduction
    loan = max(0.0, min(loan_due, available))
    if loan + 0.005 < loan_due:
        warnings.append("loan_partial")
    net = available - loan
    if net < 0:
        warnings.append("negative_net")
    if summary["nodata"] and not emp["attendance_exempt"]:
        warnings.append("no_attendance_data")
    if summary["missing"]:
        warnings.append("missing_punch")
    if not basic:
        warnings.append("no_salary")

    out = {
        "basic": salary_basic, "allowances": salary_allow, "overtime": overtime, "bonus": bonus,
        "absence_deduction": absence, "unpaid_deduction": unpaid, "late_deduction": late,
        "penalty_deduction": penalty, "gross": gross, "insurable_wage": insurable,
        "insurance": emp_ins, "tax": tax, "martyrs": martyrs, "health": health,
        "other_deduction": deduction, "loan": loan, "net": net, "employer_insurance": co_ins,
    }
    out = {k: money(v) for k, v in out.items()}
    out.update({
        "code": emp["code"], "name_en": emp["name_en"], "name_ar": emp["name_ar"],
        "job_title": emp["job_title"], "department_id": emp["department_id"],
        "bank_name": emp["bank_name"], "bank_account": emp["bank_account"],
        "insurance_no": emp["insurance_no"], "national_id": emp["national_id"],
        "absent_days": summary["absent"], "leave_days": summary["leave"], "present_days": summary["present"],
        "late_minutes": summary["late"] + summary["early"],
        "ot_hours": money(sum(ot_hours.values())), "warnings_count": warnings_count,
        "warnings": warnings,
    })
    return out


def run_payroll(db, cfg, month, today=None):
    start, end = period(month, cfg["payroll_start_day"])
    cal = Calendar(db, cfg, start, end, today)
    ins = insurance_for(db, int(month[:4]))
    entries = {}
    for r in db.execute("SELECT * FROM entries WHERE status='active' AND date>=? AND date<=?",
                        (start.isoformat(), end.isoformat())):
        entries.setdefault(r["employee_id"], []).append(r)
    due = {}
    for ln in db.execute(
            "SELECT l.*, COALESCE((SELECT SUM(p.amount) FROM loan_payments p JOIN payroll_runs r ON r.id=p.run_id"
            " WHERE p.loan_id=l.id AND r.month<>?),0) AS paid FROM loans l WHERE status='active' AND start_month<=?",
            (month, month)):
        left = ln["amount"] - ln["paid"]
        if left > 0.005:
            due.setdefault(ln["employee_id"], []).append((ln["id"], min(ln["installment"], left)))
    out = []
    for emp in db.execute("SELECT * FROM employees WHERE (hire_date IS NULL OR hire_date='' OR hire_date<=?)"
                          " AND (termination_date IS NULL OR termination_date='' OR termination_date>=?)"
                          " ORDER BY code", (end.isoformat(), start.isoformat())).fetchall():
        if emp["status"] == "terminated" and not emp["termination_date"]:
            continue
        days, summary = cal.month(emp)
        loans = due.get(emp["id"], [])
        line = payslip(cfg, ins, emp, days, summary, entries.get(emp["id"], []),
                       sum(a for _, a in loans), start, end)
        remaining, parts = line["loan"], []
        for loan_id, amount in loans:
            take = money(min(amount, remaining))
            if take > 0:
                parts.append([loan_id, take])
                remaining -= take
        line["loan_parts"] = parts
        out.append((emp["id"], line))
    return out
