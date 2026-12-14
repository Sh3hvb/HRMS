"""ZKTeco fingerprint devices: pull over the LAN (pyzk), push (ADMS) and file import.

The device is only ever read. Nothing here clears or changes records on it.
"""
import threading
import time
from datetime import datetime

from . import db as dbm


def add_punch(db, pin, ts, source, device_id=None, note=None):
    pin = str(pin).strip()
    if not pin:
        return False
    cur = db.execute("INSERT OR IGNORE INTO punches(pin,ts,source,device_id,note) VALUES(?,?,?,?,?)",
                     (pin, ts.strftime("%Y-%m-%d %H:%M:%S"), source, device_id, note))
    return cur.rowcount > 0


def _connect(device):
    from zk import ZK  # pip install pyzk
    password = str(device["password"] or "0")
    client = ZK(device["ip"], port=int(device["port"] or 4370), timeout=10,
                password=int(password) if password.isdigit() else 0,
                force_udp=bool(device["udp"]), ommit_ping=True)
    return client.connect()


def pull(db, device):
    """Read all attendance records from one device. Returns (new, total); raises on failure."""
    conn = None
    try:
        conn = _connect(device)
        records = conn.get_attendance()
        new = sum(add_punch(db, r.user_id, r.timestamp, "device", device["id"]) for r in records)
        dbm.update(db, "devices", device["id"], {"last_sync": dbm.now(), "last_error": ""})
        db.commit()
        return new, len(records)
    except Exception as exc:
        db.rollback()
        dbm.update(db, "devices", device["id"], {"last_error": f"{dbm.now()}: {exc}"[:300]})
        db.commit()
        raise
    finally:
        if conn:
            try:
                conn.disconnect()
            except Exception:
                pass


def device_users(device):
    conn = _connect(device)
    try:
        return [(str(u.user_id), u.name) for u in conn.get_users()]
    finally:
        conn.disconnect()


_lock = threading.Lock()


def sync_all(db_path):
    """Pull every enabled LAN device. Returns [(name, ok, message)]."""
    results = []
    with _lock:
        db = dbm.connect(db_path)
        try:
            for dev in db.execute("SELECT * FROM devices WHERE enabled=1 AND mode='pull'").fetchall():
                try:
                    new, total = pull(db, dev)
                    results.append((dev["name"], True, f"{new} / {total}"))
                except Exception as exc:
                    results.append((dev["name"], False, str(exc)))
        finally:
            db.close()
    return results


def start_auto_sync(db_path):
    def loop():
        while True:
            try:
                sync_all(db_path)
                db = dbm.connect(db_path)
                minutes = float(dbm.settings(db).get("sync_minutes") or 5)
                db.close()
            except Exception as exc:  # keep the loop alive whatever happens
                print("auto sync:", exc)
                minutes = 5
            time.sleep(max(1.0, minutes) * 60)

    threading.Thread(target=loop, daemon=True, name="zk-sync").start()


def parse_attlog(text):
    """Lines of 'PIN <tab> YYYY-MM-DD HH:MM:SS ...' (USB export *_attlog.dat and ADMS push).

    Yields (pin, datetime) and silently skips lines that are not punches.
    """
    for line in text.splitlines():
        parts = line.strip().split("\t")
        if len(parts) < 2:
            parts = line.split()
            if len(parts) >= 3:
                parts = [parts[0], parts[1] + " " + parts[2]]
        if len(parts) < 2:
            continue
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                yield parts[0].strip(), datetime.strptime(parts[1].strip(), fmt)
                break
            except ValueError:
                pass
