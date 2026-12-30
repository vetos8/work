"""API встроенных приложений: Проводник и Блокнот."""

from flask import Blueprint, request, send_file
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Note
from app.services import storage
from app.services.storage import StorageError
from app.utils import json_error, json_ok

apps_bp = Blueprint("apps", __name__, url_prefix="/api")


def _err(exc: StorageError):
    return json_error(str(exc), exc.status)


# ---------- Проводник ----------

@apps_bp.get("/files")
@login_required
def list_files():
    folder = request.args.get("folder", "")
    try:
        items = storage.list_user_files(current_user.id, folder)
    except StorageError as exc:
        return _err(exc)
    return json_ok({"folder": folder, "items": items})


@apps_bp.post("/files/upload")
@login_required
def upload_file():
    try:
        record = storage.save_upload(current_user.id, request.files.get("file"), request.form.get("folder", ""))
    except StorageError as exc:
        return _err(exc)
    return json_ok({"file": record.to_dict()}, 201)


@apps_bp.post("/files/folder")
@login_required
def create_folder():
    data = request.get_json(silent=True) or {}
    try:
        path = storage.create_folder(current_user.id, data.get("folder", ""), data.get("name", ""))
    except StorageError as exc:
        return _err(exc)
    return json_ok({"path": path}, 201)


@apps_bp.delete("/files")
@login_required
def delete_file():
    path = request.args.get("path", "")
    try:
        storage.delete_path(current_user.id, path)
    except StorageError as exc:
        return _err(exc)
    return json_ok()


@apps_bp.get("/files/download")
@login_required
def download_file():
    try:
        target = storage.resolve_file(current_user.id, request.args.get("path", ""))
    except StorageError as exc:
        return _err(exc)
    return send_file(target, as_attachment=True, download_name=target.name)


# ---------- Блокнот ----------

@apps_bp.get("/notes")
@login_required
def list_notes():
    notes = db.session.scalars(
        db.select(Note).where(Note.user_id == current_user.id).order_by(Note.updated_at.desc())
    ).all()
    return json_ok({"notes": [n.to_dict() for n in notes]})


@apps_bp.post("/notes")
@login_required
def create_note():
    data = request.get_json(silent=True) or {}
    note = Note(
        user_id=current_user.id,
        title=(data.get("title") or "Без названия").strip()[:200] or "Без названия",
        content=str(data.get("content", ""))[:200_000],
    )
    db.session.add(note)
    db.session.commit()
    return json_ok({"note": note.to_dict()}, 201)


@apps_bp.put("/notes/<int:note_id>")
@login_required
def update_note(note_id: int):
    note = db.session.get(Note, note_id)
    if note is None or note.user_id != current_user.id:
        return json_error("Заметка не найдена", 404)
    data = request.get_json(silent=True) or {}
    if "title" in data:
        note.title = (str(data["title"]).strip()[:200]) or "Без названия"
    if "content" in data:
        note.content = str(data["content"])[:200_000]
    db.session.commit()
    return json_ok({"note": note.to_dict()})


@apps_bp.delete("/notes/<int:note_id>")
@login_required
def delete_note(note_id: int):
    note = db.session.get(Note, note_id)
    if note is None or note.user_id != current_user.id:
        return json_error("Заметка не найдена", 404)
    db.session.delete(note)
    db.session.commit()
    return json_ok()
