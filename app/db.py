"""SQLite storage: schema, default data, settings and audit log."""
import json
import sqlite3
from datetime import datetime

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, name TEXT, password TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'hr', active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS insurance_years(
  id INTEGER PRIMARY KEY, year INTEGER UNIQUE NOT NULL, min_wage REAL, max_wage REAL,
  emp_rate REAL, co_rate REAL);
CREATE TABLE IF NOT EXISTS departments(id INTEGER PRIMARY KEY, name_en TEXT NOT NULL, name_ar TEXT);
CREATE TABLE IF NOT EXISTS shifts(
  id INTEGER PRIMARY KEY, name_en TEXT NOT NULL, name_ar TEXT, start TEXT NOT NULL, end TEXT NOT NULL,
  grace INTEGER NOT NULL DEFAULT 15, rest_days TEXT NOT NULL DEFAULT '4');
CREATE TABLE IF NOT EXISTS holidays(id INTEGER PRIMARY KEY, date TEXT UNIQUE NOT NULL, name_en TEXT, name_ar TEXT);
CREATE TABLE IF NOT EXISTS employees(
  id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, device_pin TEXT, name_en TEXT, name_ar TEXT,
  national_id TEXT, birth_date TEXT, gender TEXT, department_id INTEGER REFERENCES departments(id),
  job_title TEXT, shift_id INTEGER REFERENCES shifts(id), hire_date TEXT, contract_type TEXT,
  contract_end TEXT, probation_end TEXT, status TEXT NOT NULL DEFAULT 'active', termination_date TEXT,
  termination_reason TEXT, basic_salary REAL DEFAULT 0, allowances REAL DEFAULT 0,
  insured INTEGER DEFAULT 1, insurance_no TEXT, insurance_wage REAL, disability INTEGER DEFAULT 0,
  previous_service_years REAL DEFAULT 0, attendance_exempt INTEGER DEFAULT 0,
  phone TEXT, email TEXT, address TEXT, marital_status TEXT, military_status TEXT, education TEXT,
  bank_name TEXT, bank_account TEXT, emergency_contact TEXT, notes TEXT);
CREATE TABLE IF NOT EXISTS documents(
  id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL REFERENCES employees(id), doc_type TEXT NOT NULL,
  filename TEXT, stored TEXT, expiry TEXT, note TEXT, uploaded_at TEXT, uploaded_by TEXT);
CREATE TABLE IF NOT EXISTS custody(
  id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL REFERENCES employees(id), item TEXT NOT NULL,
  serial TEXT, given TEXT, returned TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS devices(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, mode TEXT NOT NULL DEFAULT 'pull', ip TEXT,
  port INTEGER DEFAULT 4370, password TEXT DEFAULT '0', udp INTEGER DEFAULT 0, serial TEXT,
  enabled INTEGER DEFAULT 1, last_sync TEXT, last_error TEXT);
CREATE TABLE IF NOT EXISTS punches(
  id INTEGER PRIMARY KEY, pin TEXT NOT NULL, ts TEXT NOT NULL, source TEXT, device_id INTEGER,
  note TEXT, UNIQUE(pin, ts));
CREATE INDEX IF NOT EXISTS punches_ts ON punches(ts);
CREATE TABLE IF NOT EXISTS leave_types(
  id INTEGER PRIMARY KEY, code TEXT, name_en TEXT NOT NULL, name_ar TEXT, paid_percent REAL DEFAULT 100,
  uses_annual INTEGER DEFAULT 0, calendar_days INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS leaves(
  id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL REFERENCES employees(id),
  type_id INTEGER NOT NULL REFERENCES leave_types(id), start TEXT NOT NULL, end TEXT NOT NULL,
  days REAL, status TEXT NOT NULL DEFAULT 'pending', note TEXT, source TEXT, created_by TEXT,
  created_at TEXT, decided_by TEXT);
CREATE TABLE IF NOT EXISTS leave_adjustments(
  id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL REFERENCES employees(id), year INTEGER NOT NULL,
  days REAL NOT NULL, note TEXT);
CREATE TABLE IF NOT EXISTS entries(
  id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL REFERENCES employees(id), date TEXT NOT NULL,
  category TEXT NOT NULL, unit TEXT NOT NULL, value REAL NOT NULL DEFAULT 0, reason TEXT, source TEXT,
  status TEXT NOT NULL DEFAULT 'active', created_by TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS loans(
  id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL REFERENCES employees(id), date TEXT,
  amount REAL NOT NULL, installment REAL NOT NULL, start_month TEXT NOT NULL, note TEXT,
  status TEXT NOT NULL DEFAULT 'active');
CREATE TABLE IF NOT EXISTS payroll_runs(
  id INTEGER PRIMARY KEY, month TEXT UNIQUE NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
  created_at TEXT, created_by TEXT, approved_by TEXT, approved_at TEXT);
CREATE TABLE IF NOT EXISTS payroll_lines(
  id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES payroll_runs(id) ON DELETE CASCADE,
  employee_id INTEGER NOT NULL REFERENCES employees(id), data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS loan_payments(
  id INTEGER PRIMARY KEY, loan_id INTEGER NOT NULL REFERENCES loans(id),
  run_id INTEGER NOT NULL REFERENCES payroll_runs(id) ON DELETE CASCADE, amount REAL NOT NULL);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, at TEXT, user TEXT, action TEXT, detail TEXT);
"""

DEFAULT_TAX_BRACKETS = [[40000, 0], [55000, 10], [70000, 15], [200000, 20],
                        [400000, 22.5], [1200000, 25], [None, 27.5]]
DEFAULT_PHASE_OUT = [600000, 700000, 800000, 900000, 1200000]

DEFAULT_SETTINGS = {
    "company_en": "My Company", "company_ar": "شركتي",
    "payroll_start_day": "1", "days_per_month": "30", "hours_per_day": "8",
    "deduction_base": "basic", "absence_factor": "1",
    "late_rule": "minutes", "late_tiers": "15:0.25, 30:0.5, 60:1",
    "penalty_cap_days": "5",
    "auto_overtime": "0", "min_overtime": "30",
    "ot_day": "1.35", "ot_night": "1.70", "ot_rest": "2", "ot_holiday": "2",
    "night_start": "19:00", "night_end": "07:00",
    "tax_exemption": "20000", "tax_brackets": json.dumps(DEFAULT_TAX_BRACKETS),
    "tax_phase_out": json.dumps(DEFAULT_PHASE_OUT),
    "martyrs_rate": "0.05", "health_rate": "0",
    "casual_limit": "7", "casual_max_consecutive": "2",
    "attendance_from": "", "sync_minutes": "5",
    "required_docs": "national_id,birth_certificate,qualification,military,criminal_record,"
                     "work_card,medical_111,insurance_print,photos,contract,form_1",
}

LEAVE_TYPES = [
    ("annual", "Annual leave", "إجازة اعتيادية", 100, 1, 0),
    ("casual", "Casual leave", "إجازة عارضة", 100, 1, 0),
    ("sick", "Sick leave", "إجازة مرضية", 100, 0, 1),
    ("unpaid", "Unpaid leave", "إجازة بدون أجر", 0, 0, 0),
    ("maternity", "Maternity leave", "إجازة وضع", 100, 0, 1),
    ("paternity", "Paternity leave", "إجازة أبوة", 100, 0, 0),
    ("hajj", "Hajj / pilgrimage leave", "إجازة حج", 100, 0, 1),
    ("mission", "Business mission", "مأمورية", 100, 0, 0),
    ("exam", "Exam leave", "إجازة امتحانات", 100, 0, 0),
]


def connect(path):
    db = sqlite3.connect(path, timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DB_PATH"])
    return g.db


def close_db(_=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(path):
    db = connect(path)
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript(SCHEMA)
    for k, v in DEFAULT_SETTINGS.items():
        db.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
    if not db.execute("SELECT 1 FROM leave_types").fetchone():
        db.executemany("INSERT INTO leave_types(code,name_en,name_ar,paid_percent,uses_annual,calendar_days)"
                       " VALUES(?,?,?,?,?,?)", LEAVE_TYPES)
    if not db.execute("SELECT 1 FROM insurance_years").fetchone():
        db.executemany("INSERT INTO insurance_years(year,min_wage,max_wage,emp_rate,co_rate) VALUES(?,?,?,?,?)",
                       [(2025, 2300, 14500, 11, 18.75), (2026, 2700, 16700, 11, 18.75),
                        (2027, 3200, 19300, 11.5, 19.25)])
    if not db.execute("SELECT 1 FROM shifts").fetchone():
        db.execute("INSERT INTO shifts(name_en,name_ar,start,end,grace,rest_days) VALUES"
                   "('Morning','صباحية','08:00','16:00',15,'4')")
    if not db.execute("SELECT 1 FROM departments").fetchone():
        db.executemany("INSERT INTO departments(name_en,name_ar) VALUES(?,?)",
                       [("Human Resources", "الموارد البشرية"), ("Finance", "الحسابات"),
                        ("Production", "الإنتاج"), ("Quality", "الجودة"),
                        ("Maintenance", "الصيانة"), ("Warehouse", "المخازن")])
    db.commit()
    db.close()


def settings(db):
    out = dict(DEFAULT_SETTINGS)
    out.update({r["key"]: r["value"] for r in db.execute("SELECT key,value FROM settings")})
    return out


def set_setting(db, key, value):
    db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
               (key, value))


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def insert(db, table, data):
    cols = ",".join(data)
    marks = ",".join("?" * len(data))
    return db.execute(f"INSERT INTO {table}({cols}) VALUES({marks})", list(data.values())).lastrowid


def update(db, table, row_id, data):
    sets = ",".join(f"{c}=?" for c in data)
    db.execute(f"UPDATE {table} SET {sets} WHERE id=?", list(data.values()) + [row_id])


def audit(db, user, action, detail=""):
    db.execute("INSERT INTO audit(at,user,action,detail) VALUES(?,?,?,?)", (now(), user, action, detail[:500]))
