from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from typing import Optional, List
import sqlite3
import hashlib
import secrets
import time
import os

app = FastAPI(title="Mario World API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_PATH = "/data/marioworld.db"

def get_db():
    os.makedirs("/data", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            token TEXT,
            created_at REAL DEFAULT (unixepoch()),
            avatar INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT NOT NULL,
            score INTEGER NOT NULL,
            level INTEGER NOT NULL,
            coins INTEGER NOT NULL,
            time_played REAL NOT NULL,
            created_at REAL DEFAULT (unixepoch()),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
    """)
    conn.commit()
    conn.close()

init_db()

class RegisterRequest(BaseModel):
    username: str
    password: str
    avatar: Optional[int] = 0

class ScoreSubmit(BaseModel):
    score: int
    level: int
    coins: int
    time_played: float
    token: str

def hash_password(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()

def get_user_by_token(token: str):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE token=?", (token,)).fetchone()
    conn.close()
    return user

@app.post("/api/register")
def register(req: RegisterRequest):
    if len(req.username) < 3 or len(req.password) < 4:
        raise HTTPException(400, "Username >= 3 chars, password >= 4 chars")
    conn = get_db()
    try:
        conn.execute("INSERT INTO users (username, password_hash, avatar) VALUES (?,?,?)",
                     (req.username, hash_password(req.password), req.avatar))
        conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Username already taken")
    finally:
        conn.close()
    return {"message": "Registered successfully"}

@app.post("/api/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE username=?", (form.username,)).fetchone()
    if not user or user["password_hash"] != hash_password(form.password):
        conn.close()
        raise HTTPException(401, "Invalid credentials")
    token = secrets.token_hex(32)
    conn.execute("UPDATE users SET token=? WHERE id=?", (token, user["id"]))
    conn.commit()
    conn.close()
    return {"access_token": token, "username": form.username, "avatar": user["avatar"]}

@app.post("/api/score")
def submit_score(req: ScoreSubmit):
    user = get_user_by_token(req.token)
    if not user:
        raise HTTPException(401, "Invalid token")
    conn = get_db()
    conn.execute("INSERT INTO scores (user_id, username, score, level, coins, time_played) VALUES (?,?,?,?,?,?)",
                 (user["id"], user["username"], req.score, req.level, req.coins, req.time_played))
    conn.commit()
    conn.close()
    return {"message": "Score saved"}

@app.get("/api/leaderboard")
def leaderboard():
    conn = get_db()
    rows = conn.execute("""
        SELECT username, MAX(score) as best_score, MAX(level) as best_level, SUM(coins) as total_coins
        FROM scores GROUP BY username ORDER BY best_score DESC LIMIT 20
    """).fetchall()
    conn.close()
    return [{"username": r["username"], "best_score": r["best_score"], "best_level": r["best_level"], "total_coins": r["total_coins"]} for r in rows]

@app.get("/api/profile")
def profile(token: str):
    user = get_user_by_token(token)
    if not user:
        raise HTTPException(401, "Invalid token")
    conn = get_db()
    scores = conn.execute("SELECT * FROM scores WHERE user_id=? ORDER BY score DESC LIMIT 10", (user["id"],)).fetchall()
    conn.close()
    return {
        "username": user["username"],
        "avatar": user["avatar"],
        "scores": [{"score": s["score"], "level": s["level"], "coins": s["coins"]} for s in scores]
    }

@app.get("/health")
def health():
    return {"status": "ok"}
