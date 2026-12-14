# HRMS — نظام الموارد البشرية

Arabic and English HR system that runs on one company PC. Everyone else opens it in a browser on the same network.

## Start (Windows)

1. Install **Python 3.10 or newer** from python.org and tick **Add python.exe to PATH**.
2. Unzip this folder somewhere permanent, for example `C:\HRMS`.
3. Double-click **start.bat**. The first run downloads what it needs, so it needs internet once.
4. Open `http://localhost:8000`, create the administrator account, and sign in.
5. Other PCs open the network address printed in the black window. Allow Python in Windows Firewall when asked.

Keep that window open: closing it stops the system. To start it with Windows, put a shortcut to `start.bat` in `shell:startup`.

To try it with made-up data first: run `start.bat` once, then `.venv\Scripts\python demo.py` and open
`http://localhost:8001` (user `demo`, password `demo12345`). Your real data is not touched.

## First-time set-up, in this order

1. **Company rules**: payroll start day, late rule, overtime rates, "count attendance from".
2. **Departments**, **Shifts**, **Official holidays** (holidays are not pre-filled).
3. **Employees**: download the Excel template under Employees → Excel upload.
4. **Fingerprint devices** (below).
5. **Leave balances → Carry over / adjust**: opening balances.
6. **Users**: give Finance its own login.

## Connecting the ZK device

The number enrolled on the device must equal the employee code, or the "Fingerprint ID" field in the employee file.
With several devices, one person must have the same number on all of them.

**A. LAN (most models, e.g. K40, iClock, uFace).** Give the device a fixed IP (Menu → Comm → Ethernet).
In Fingerprint devices add it: connection "This server reads the device", the IP, port 4370, and the Comm Key
(0 unless you set one). Press **Read fingerprint devices now**; after that it reads every 5 minutes.

**B. ADMS / cloud push.** Add it with connection "Device sends to this server" and its serial number.
On the device (Comm → Cloud server / ADMS) enter this PC's IP and port 8000.

**C. USB.** Export `attlog.dat` to a flash drive and upload it under Daily attendance → Import from file.

The system only reads the device; it never deletes records from it.

## Monthly payroll

Enter vacations, penalties, bonuses and permissions → check Daily attendance for "One punch only" →
approve overtime on the Monthly sheet → Payroll → Calculate → review the "Check" column → Approve and lock →
print payslips / export Excel (payroll, bank transfer, social insurance).

## How it calculates

* Social insurance by year: 2026 = 11% / 18.75%, limits 2,700–16,700; 2027 = 11.5% / 19.25%, limits 3,200–19,300.
* Salary tax: 2026 brackets, 20,000 annual exemption, lower brackets removed above 600k. Each month is
  annualised on its own; **the year-end tax settlement is not included**.
* Martyrs fund 0.05% of gross. Penalties are capped at 5 days of basic salary a month.
* Day rate = basic ÷ 30; hour rate = day rate ÷ 8 (both can be changed).
* A day on which nobody at all punched is shown as "No data" and is not deducted.

**Before paying from it, run one month beside your current payroll sheet and compare, and have your accountant
confirm the tax and insurance settings.**

## Backup and safety

* A daily copy of the database is kept in `data\backups` (30 days). Uploaded papers are in `data\uploads`.
* **Download backup** (administrator) gives one zip with both. Keep a copy off this PC every week.
* To restore: stop the system, put `hrms.db` and `uploads` from the zip into `data`, delete `hrms.db-wal`
  and `hrms.db-shm` if present, and start again.
* Use it on the company network only. Do not open it to the internet: it has no HTTPS.

## بالعربي باختصار

ثبّت Python ثم شغّل `start.bat` وافتح `http://localhost:8000` وأنشئ حساب المدير. زر اللغة أعلى الشاشة.
رقم الموظف على جهاز البصمة يجب أن يطابق كود الموظف. راجع أول شهر مرتبات مع الشيت الحالي قبل الصرف.

