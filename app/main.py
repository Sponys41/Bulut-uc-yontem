import os
import socket
from datetime import timezone

from fastapi import FastAPI, HTTPException, Query, Response
from pydantic import BaseModel, Field

from app.db import get_cursor

app = FastAPI(title="Not Servisi")

DEPLOY_METHOD = os.getenv("DEPLOY_METHOD", "yerel")
INSTANCE = socket.gethostname()


class NoteIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(default="", max_length=5000)


def to_note(row):
    # Veritabanı saati UTC tutuyor, cevapta bunu açıkça belirtiyoruz.
    return {**row, "created_at": row["created_at"].replace(tzinfo=timezone.utc)}


@app.get("/health")
def health():
    # Veritabanına dokunmuyor: cold start ölçümünde sadece uygulamanın gecikmesini görürüz.
    return {"status": "ok", "method": DEPLOY_METHOD, "instance": INSTANCE}


@app.get("/notes")
def list_notes(limit: int = Query(default=20, ge=1, le=100)):
    with get_cursor() as cur:
        cur.execute(
            "SELECT TOP (%s) id, title, content, created_at FROM dbo.notes ORDER BY id DESC",
            (limit,),
        )
        rows = cur.fetchall()
    return [to_note(row) for row in rows]


@app.post("/notes", status_code=201)
def create_note(note: NoteIn):
    with get_cursor() as cur:
        cur.execute(
            "INSERT INTO dbo.notes (title, content) "
            "OUTPUT INSERTED.id, INSERTED.title, INSERTED.content, INSERTED.created_at "
            "VALUES (%s, %s)",
            (note.title, note.content),
        )
        rows = cur.fetchall()
    return to_note(rows[0])


@app.get("/notes/{note_id}")
def get_note(note_id: int):
    with get_cursor() as cur:
        cur.execute(
            "SELECT id, title, content, created_at FROM dbo.notes WHERE id = %s",
            (note_id,),
        )
        rows = cur.fetchall()
    if not rows:
        raise HTTPException(status_code=404, detail="Not bulunamadı")
    return to_note(rows[0])


@app.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: int):
    with get_cursor() as cur:
        cur.execute("DELETE FROM dbo.notes WHERE id = %s", (note_id,))
        deleted = cur.rowcount
    if deleted == 0:
        raise HTTPException(status_code=404, detail="Not bulunamadı")
    return Response(status_code=204)