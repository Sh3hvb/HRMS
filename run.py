"""Start the HR system:  python run.py   (then open http://localhost:8000)"""
import os
import socket
import sqlite3
import threading
import time
from datetime import date
from pathlib import Path

from waitress import serve

from app import create_app, zk


def daily_backup(data_dir):
    """Keep one database copy per day for the last 30 days."""
    folder = Path(data_dir) / "backups"
    folder.mkdir(exist_ok=True)

    def loop():
        while True:
            try:
                target = folder / f"hrms-{date.today()}.db"
                if not target.exists():
                    src = sqlite3.connect(Path(data_dir) / "hrms.db")
                    dst = sqlite3.connect(target)
                    src.backup(dst)
                    dst.close()
                    src.close()
                    for old in sorted(folder.glob("hrms-*.db"))[:-30]:
                        old.unlink()
            except Exception as exc:
                print("backup:", exc)
            time.sleep(3600)

    threading.Thread(target=loop, daemon=True).start()


if __name__ == "__main__":
    app = create_app()
    port = int(os.environ.get("HRMS_PORT", 8000))
    zk.start_auto_sync(app.config["DB_PATH"])
    daily_backup(app.config["DATA_DIR"])
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("10.255.255.255", 1))
        address = probe.getsockname()[0]
        probe.close()
    except OSError:
        address = "this-computer-ip"
    print(f"HR system running.\n  On this computer:  http://localhost:{port}\n  On the network:    http://{address}:{port}")
    serve(app, host="0.0.0.0", port=port, threads=8)
