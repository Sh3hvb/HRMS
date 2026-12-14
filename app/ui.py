"""Shared helpers: language, permissions, forms, tables and the generic add/edit/delete screens."""
from datetime import datetime
from functools import wraps

from flask import abort, flash, g, redirect, render_template, request, session, url_for

from . import db as dbm
from .i18n import AR


def lang():
    return session.get("lang", "en")


def t(s, **kw):
    out = AR.get(s, s) if lang() == "ar" else s
    return out.format(**kw) if kw else out


def nm(row):
    """The row's name in the current language."""
    if not row:
        return ""
    a, b = ("name_ar", "name_en") if lang() == "ar" else ("name_en", "name_ar")
    keys = row.keys()
    return (row[a] if a in keys else "") or (row[b] if b in keys else "") or ""


def roles(*allowed):
    def wrap(fn):
        @wraps(fn)
        def inner(*a, **kw):
            if g.user["role"] != "admin" and g.user["role"] not in allowed:
                abort(403)
            return fn(*a, **kw)

        return inner

    return wrap


def can(*allowed):
    return g.user is not None and (g.user["role"] == "admin" or g.user["role"] in allowed)


def log(action, detail=""):
    dbm.audit(dbm.get_db(), g.user["username"] if g.user else "-", action, detail)


class F:
    """A form field."""

    def __init__(self, name, label, type="text", options=None, required=False, help="", default=""):
        self.name, self.label, self.type, self.options = name, label, type, options
        self.required, self.help, self.default = required, help, default

    def choices(self):
        return self.options() if callable(self.options) else (self.options or [])


def options_from(table, order="id"):
    def load():
        return [(str(r["id"]), nm(r)) for r in dbm.get_db().execute(f"SELECT * FROM {table} ORDER BY {order}")]

    return load


def employee_options(active_only=True):
    def load():
        q = "SELECT * FROM employees" + (" WHERE status='active'" if active_only else "") + " ORDER BY code"
        return [(str(r["id"]), f"{r['code']} - {nm(r)}") for r in dbm.get_db().execute(q)]

    return load


def read_form(fields):
    """Collect submitted values; returns (data, errors)."""
    from .excel import RowError, to_date, to_number

    data, errors = {}, []
    for f in fields:
        if f.type == "checkbox":
            data[f.name] = 1 if request.form.get(f.name) else 0
            continue
        if f.type == "multi":
            data[f.name] = ",".join(request.form.getlist(f.name))
        else:
            data[f.name] = request.form.get(f.name, "").strip()
        if f.required and not data[f.name]:
            errors.append(t("{field} is required", field=t(f.label)))
            continue
        try:
            if f.type == "number":
                data[f.name] = to_number(data[f.name])
                if data[f.name] < 0:
                    errors.append(t("{field} cannot be negative", field=t(f.label)))
            elif f.type == "signed":
                data[f.name] = to_number(data[f.name])
            elif f.type == "date":
                data[f.name] = to_date(data[f.name])
            elif f.type in ("time", "month") and data[f.name]:
                datetime.strptime(data[f.name], "%H:%M" if f.type == "time" else "%Y-%m")
        except RowError as exc:
            errors.append(f"{t(f.label)}: {exc}")
        except ValueError:
            errors.append(t("Invalid choice for {field}", field=t(f.label)))
        if f.type == "select" and data[f.name] and data[f.name] not in [str(v) for v, _ in f.choices()]:
            errors.append(t("Invalid choice for {field}", field=t(f.label)))
    return data, errors


def form_page(title, fields, values, action=None, submit="Save", back=None, note=""):
    return render_template("form.html", title=title, fields=fields, values=values, action=action,
                           submit=submit, back=back, note=note)


def crud(bp, path, name, table, fields, columns, allowed, title, order="id DESC"):
    """List / add / edit / delete screens for a simple table.

    columns = [(label, function(row) -> text)]
    """

    @bp.route(f"/{path}", endpoint=f"{name}_list")
    @roles(*allowed)
    def list_():
        rows = dbm.get_db().execute(f"SELECT * FROM {table} ORDER BY {order}").fetchall()
        items = [{"cells": [fn(r) for _, fn in columns],
                  "edit": url_for(f".{name}_edit", row_id=r["id"]),
                  "delete": url_for(f".{name}_delete", row_id=r["id"])} for r in rows]
        return render_template("list.html", title=title, headers=[c for c, _ in columns], items=items,
                               add=url_for(f".{name}_edit", row_id=0))

    @bp.route(f"/{path}/<int:row_id>", methods=["GET", "POST"], endpoint=f"{name}_edit")
    @roles(*allowed)
    def edit(row_id):
        db = dbm.get_db()
        row = db.execute(f"SELECT * FROM {table} WHERE id=?", (row_id,)).fetchone() if row_id else None
        if row_id and not row:
            abort(404)
        values = dict(row) if row else {f.name: f.default for f in fields}
        if request.method == "POST":
            data, errors = read_form(fields)
            values = data
            if not errors:
                try:
                    if row:
                        dbm.update(db, table, row_id, data)
                    else:
                        dbm.insert(db, table, data)
                    log(f"save {table}", str(row_id or "new"))
                    db.commit()
                    flash(t("Saved"))
                    return redirect(url_for(f".{name}_list"))
                except db.IntegrityError:
                    db.rollback()
                    errors.append(t("This record already exists"))
            for e in errors:
                flash(e, "error")
        return form_page(title, fields, values, back=url_for(f".{name}_list"))

    @bp.route(f"/{path}/<int:row_id>/delete", methods=["POST"], endpoint=f"{name}_delete")
    @roles(*allowed)
    def delete(row_id):
        db = dbm.get_db()
        try:
            db.execute(f"DELETE FROM {table} WHERE id=?", (row_id,))
            log(f"delete {table}", str(row_id))
            db.commit()
            flash(t("Deleted"))
        except db.IntegrityError:
            db.rollback()
            flash(t("Cannot delete: it is used by other records"), "error")
        return redirect(url_for(f".{name}_list"))
