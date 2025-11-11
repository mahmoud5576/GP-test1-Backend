from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
import sqlite3, os, shutil
from datetime import datetime

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# تأكد إن فولدر الداتا موجود
os.makedirs("data/uploads", exist_ok=True)

# إنشاء أو فتح قاعدة البيانات
conn = sqlite3.connect("data/database.db", check_same_thread=False)
cur = conn.cursor()

# إنشاء الجداول
cur.executescript("""
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER,
    role TEXT,
    content TEXT,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT,
    path TEXT,
    uploaded_at TEXT,
    indexed INTEGER DEFAULT 0
);
""")
conn.commit()

# =============================
#     API Endpoints
# =============================

@app.get("/v1/health")
def health():
    return {"status": "ok"}

@app.post("/v1/chat/new")
def new_chat(title: str = "New Conversation"):
    created_at = datetime.now().isoformat()
    cur.execute("INSERT INTO conversations (title, created_at) VALUES (?, ?)", (title, created_at))
    conn.commit()
    return {"id": cur.lastrowid, "title": title, "created_at": created_at}

@app.get("/v1/chat/{cid}")
def get_chat(cid: int):
    cur.execute("SELECT * FROM conversations WHERE id=?", (cid,))
    conv = cur.fetchone()
    if not conv:
        return {"error": "Conversation not found"}
    cur.execute("SELECT * FROM messages WHERE conversation_id=?", (cid,))
    msgs = cur.fetchall()
    return {
        "conversation": {"id": conv[0], "title": conv[1], "created_at": conv[2]},
        "messages": [
            {"id": m[0], "conversation_id": m[1], "role": m[2], "content": m[3], "created_at": m[4]}
            for m in msgs
        ],
    }

@app.post("/v1/chat/{cid}/add")
def add_message(cid: int, role: str, content: str):
    created_at = datetime.now().isoformat()
    cur.execute(
        "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, ?, ?, ?)",
        (cid, role, content, created_at),
    )
    conn.commit()
    return {"status": "added"}

@app.get("/v1/settings")
def get_settings():
    cur.execute("SELECT * FROM settings")
    rows = cur.fetchall()
    return {r[0]: r[1] for r in rows}

@app.post("/v1/settings")
def set_setting(key: str, value: str):
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    conn.commit()
    return {"status": "saved"}

@app.post("/v1/files/upload")
def upload_file(file: UploadFile = File(...)):
    upload_path = f"data/uploads/{file.filename}"
    with open(upload_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    cur.execute(
        "INSERT INTO documents (filename, path, uploaded_at, indexed) VALUES (?, ?, ?, 0)",
        (file.filename, upload_path, datetime.now().isoformat()),
    )
    conn.commit()
    return {"filename": file.filename, "path": upload_path}

@app.get("/v1/files/list")
def list_files():
    cur.execute("SELECT * FROM documents")
    rows = cur.fetchall()
    return [
        {"id": r[0], "filename": r[1], "path": r[2], "uploaded_at": r[3], "indexed": bool(r[4])}
        for r in rows
    ]

@app.delete("/v1/files/{fid}")
def delete_file(fid: int):
    cur.execute("SELECT path FROM documents WHERE id=?", (fid,))
    row = cur.fetchone()
    if row:
        try:
            os.remove(row[0])
        except:
            pass
        cur.execute("DELETE FROM documents WHERE id=?", (fid,))
        conn.commit()
    return {"status": "deleted"}
