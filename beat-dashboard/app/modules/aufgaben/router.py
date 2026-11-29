"""/api/aufgaben/* – einfache To-do-Liste (auch vom Sprach-Assistenten befüllt)."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator

from ... import db

router = APIRouter()


class TaskIn(BaseModel):
    title: str
    due_date: str | None = None
    due_time: str = ""
    notes: str = ""

    @field_validator("title")
    @classmethod
    def _t(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Titel fehlt")
        return v[:300]

    @field_validator("due_date")
    @classmethod
    def _d(cls, v):
        return date.fromisoformat(v).isoformat() if v else None


@router.get("")
def list_tasks():
    today = date.today()
    with db.tx() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT * FROM tasks WHERE archived=0 AND (done=0 OR done_at >= ?) ORDER BY done, COALESCE(due_date,'9999'), due_time, id",
            ((today - timedelta(days=7)).isoformat(),))]
        posts = [dict(r) for r in c.execute("SELECT date, time, platform, title, status FROM posts WHERE date BETWEEN ? AND ? ORDER BY date, time",
                                            (today.isoformat(), (today + timedelta(days=6)).isoformat()))] if _has(c, "posts") else []
        shoots = [dict(r) for r in c.execute("SELECT date, call_time, title, location, status FROM shoots WHERE date BETWEEN ? AND ? AND status<>'abgesagt' ORDER BY date",
                                             (today.isoformat(), (today + timedelta(days=6)).isoformat()))] if _has(c, "shoots") else []
    return {"today": today.isoformat(), "tasks": rows, "posts": posts, "shoots": shoots}


def _has(c, table):
    return c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is not None


@router.post("")
def add_task(t: TaskIn):
    with db.tx() as c:
        cur = c.execute("INSERT INTO tasks(title, due_date, due_time, notes) VALUES(?,?,?,?)", (t.title, t.due_date, t.due_time, t.notes))
    return {"ok": True, "id": cur.lastrowid}


@router.post("/{tid}/toggle")
def toggle(tid: int):
    with db.tx() as c:
        r = c.execute("SELECT done FROM tasks WHERE id=?", (tid,)).fetchone()
        if not r:
            raise HTTPException(404, "Aufgabe nicht gefunden")
        c.execute("UPDATE tasks SET done=?, done_at=? WHERE id=?",
                  (0 if r["done"] else 1, None if r["done"] else date.today().isoformat(), tid))
    return {"ok": True}


@router.post("/{tid}/archive")
def archive(tid: int):
    with db.tx() as c:
        c.execute("UPDATE tasks SET archived=1 WHERE id=?", (tid,))
    return {"ok": True}
