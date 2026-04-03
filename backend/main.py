from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from typing import Optional
import sqlite3, hashlib, secrets, os

app = FastAPI(title="Mario World 3D API")
app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_credentials=True,allow_methods=["*"],allow_headers=["*"])

DB = "/data/marioworld.db"

def db():
    os.makedirs("/data",exist_ok=True)
    c=sqlite3.connect(DB);c.row_factory=sqlite3.Row;return c

def init():
    c=db()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,username TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,token TEXT,avatar INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS scores(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,username TEXT,score INTEGER,level INTEGER,coins INTEGER,time_played REAL,created_at REAL DEFAULT(unixepoch()));
    """)
    c.commit();c.close()
init()

class Reg(BaseModel):
    username:str;password:str;avatar:Optional[int]=0

class Score(BaseModel):
    score:int;level:int;coins:int;time_played:float;token:str

def hp(p): return hashlib.sha256(p.encode()).hexdigest()
def gut(t):
    c=db();u=c.execute("SELECT * FROM users WHERE token=?",(t,)).fetchone();c.close();return u

@app.post("/api/register")
def register(r:Reg):
    if len(r.username)<3 or len(r.password)<4: raise HTTPException(400,"Too short")
    c=db()
    try: c.execute("INSERT INTO users(username,password_hash,avatar)VALUES(?,?,?)",(r.username,hp(r.password),r.avatar));c.commit()
    except: raise HTTPException(409,"Username taken")
    finally: c.close()
    return{"ok":True}

@app.post("/api/login")
def login(f:OAuth2PasswordRequestForm=Depends()):
    c=db();u=c.execute("SELECT * FROM users WHERE username=?",(f.username,)).fetchone()
    if not u or u["password_hash"]!=hp(f.password): c.close();raise HTTPException(401,"Invalid credentials")
    t=secrets.token_hex(32)
    c.execute("UPDATE users SET token=? WHERE id=?",(t,u["id"]));c.commit();c.close()
    return{"access_token":t,"username":f.username,"avatar":u["avatar"]}

@app.post("/api/score")
def score(s:Score):
    u=gut(s.token)
    if not u: raise HTTPException(401,"Bad token")
    c=db();c.execute("INSERT INTO scores(user_id,username,score,level,coins,time_played)VALUES(?,?,?,?,?,?)",(u["id"],u["username"],s.score,s.level,s.coins,s.time_played));c.commit();c.close()
    return{"ok":True}

@app.get("/api/leaderboard")
def lb():
    c=db();rows=c.execute("SELECT username,MAX(score) best_score,MAX(level) best_level,SUM(coins) total_coins FROM scores GROUP BY username ORDER BY best_score DESC LIMIT 20").fetchall();c.close()
    return[{"username":r["username"],"best_score":r["best_score"],"best_level":r["best_level"],"total_coins":r["total_coins"]}for r in rows]

@app.get("/health")
def health(): return{"ok":True}
