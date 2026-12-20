import os
import socket

from fastapi import FastAPI, HTTPException, Query, Response
from pydantic import BaseModel, Field

from app.db import get_pool

app = FastAPI(title="Not Servisi")

DEPLOY_METHOD = os.getenv("DEPLOY_METHOD", "yerel")
INSTANCE = socket.gethostname()


class NoteIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(default="", max_length=5000)


@app.get("/health")
def health():
    # Veritabanına dokunmuyor: cold start ölçümünde sadece uygulamanın gecikmesini görürüz.
    return {"status": "ok", "method": DEPLOY_METHOD, "instance": INSTANCE}


@app.get("/notes")
def list_notes(limit: int = Query(default=20, ge=1, le=100)):
    with get_pool().connection() as conn:
        return conn.execute(
            "SELECT id, title, content, created_at FROM notes ORDER BY id DESC LIMIT %s",
            (limit,),
        ).fetchall()


@app.post("/notes", status_code=201)
def create_note(note: NoteIn):
    with get_pool().connection() as conn:
        return conn.execute(
            "INSERT INTO notes (title, content) VALUES (%s, %s) "
            "RETURNING id, title, content, created_at",
            (note.title, note.content),
        ).fetchone()


@app.get("/notes/{note_id}")
def get_note(note_id: int):
    with get_pool().connection() as conn:
        row = conn.execute(
            "SELECT id, title, content, created_at FROM notes WHERE id = %s",
            (note_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Not bulunamadı")
    return row


@app.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: int):
    with get_pool().connection() as conn:
        deleted = conn.execute("DELETE FROM notes WHERE id = %s", (note_id,)).rowcount
    if deleted == 0:
        raise HTTPException(status_code=404, detail="Not bulunamadı")
    return Response(status_code=204)