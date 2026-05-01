"""
Simple Student / Teacher API
============================
USER endpoints (from before):
    POST /register             -> create a user (role: student or teacher)
    POST /login                -> "Welcome Teacher <name>" or "Welcome Student <name>"
    GET  /users                -> all usernames split into students | teachers

COURSE endpoints (new):
    POST   /courses            -> teacher only: create a course
    GET    /courses            -> anyone: view all courses (students & teachers)
    PUT    /courses/{id}       -> teacher only: update a course's title
    DELETE /courses/{id}       -> teacher only: delete a course

Tech: FastAPI + SQLite (database.db) + bcrypt

Run:
    uvicorn main:app --reload
"""

import sqlite3
from contextlib import asynccontextmanager

import bcrypt
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


# =============================================================
# 1. DATABASE
# =============================================================
DB_FILE = "database.db"


def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row     # access columns by name
    return conn


def init_db():
    """Create both tables if they don't already exist."""
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            username        TEXT UNIQUE NOT NULL,
            hashed_password TEXT NOT NULL,
            role            TEXT NOT NULL          -- 'student' or 'teacher'
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS courses (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            title            TEXT NOT NULL,
            teacher_username TEXT NOT NULL          -- which teacher created it
        )
    """)
    conn.commit()
    conn.close()


# =============================================================
# 2. APP  (init the DB on startup)
# =============================================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Student / Teacher API", lifespan=lifespan)


# =============================================================
# 3. REQUEST MODELS
# =============================================================
class RegisterRequest(BaseModel):
    username: str
    password: str
    role: str          # "student" or "teacher"


class LoginRequest(BaseModel):
    username: str
    password: str


class CourseRequest(BaseModel):
    """Used for creating and updating a course."""
    username: str       # who is doing it
    password: str       # their password (for verification)
    title: str          # the course title


class CourseDeleteRequest(BaseModel):
    """Used for deleting a course (no title needed)."""
    username: str
    password: str


# =============================================================
# 4. SHARED HELPER: verify the caller is a logged-in TEACHER.
#    Used by every teacher-only endpoint so we don't repeat the check.
# =============================================================
def verify_teacher(username: str, password: str) -> dict:
    conn = get_db()
    user = conn.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()
    conn.close()

    # 1. Username + password must match
    if not user or not bcrypt.checkpw(
        password.encode(), user["hashed_password"].encode()
    ):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    # 2. Role must be 'teacher'
    if user["role"] != "teacher":
        raise HTTPException(status_code=403, detail="Only teachers can do this")

    return user


# =============================================================
# 5. USER ENDPOINTS  (unchanged from before)
# =============================================================
@app.post("/register")
def register(req: RegisterRequest):
    role = req.role.lower().strip()
    if role not in ("student", "teacher"):
        raise HTTPException(status_code=400,
                            detail="role must be 'student' or 'teacher'")

    hashed = bcrypt.hashpw(req.password.encode(), bcrypt.gensalt()).decode()
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users (username, hashed_password, role) VALUES (?, ?, ?)",
            (req.username, hashed, role),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(status_code=400, detail="Username already exists")
    conn.close()
    return {"message": f"{role.capitalize()} '{req.username}' registered successfully"}


@app.post("/login")
def login(req: LoginRequest):
    conn = get_db()
    user = conn.execute(
        "SELECT * FROM users WHERE username = ?", (req.username,)
    ).fetchone()
    conn.close()

    if not user or not bcrypt.checkpw(
        req.password.encode(), user["hashed_password"].encode()
    ):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    role_label = user["role"].capitalize()
    return {"message": f"Welcome {role_label} {user['username']}"}


@app.get("/users")
def list_users():
    conn = get_db()
    rows = conn.execute("SELECT username, role FROM users").fetchall()
    conn.close()
    students = [r["username"] for r in rows if r["role"] == "student"]
    teachers = [r["username"] for r in rows if r["role"] == "teacher"]
    return {"students": students, "teachers": teachers}


# =============================================================
# 6. COURSE ENDPOINTS
# =============================================================

# ---- TEACHER ONLY: create a course ----
@app.post("/courses")
def create_course(req: CourseRequest):
    teacher = verify_teacher(req.username, req.password)
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO courses (title, teacher_username) VALUES (?, ?)",
        (req.title, teacher["username"]),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return {
        "message": "Course created",
        "id": new_id,
        "title": req.title,
        "teacher_username": teacher["username"],
    }


# ---- ANYONE: view all courses (students AND teachers can both see) ----
@app.get("/courses")
def list_courses():
    conn = get_db()
    rows = conn.execute(
        "SELECT id, title, teacher_username FROM courses"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ---- TEACHER ONLY: update a course's title ----
@app.put("/courses/{course_id}")
def update_course(course_id: int, req: CourseRequest):
    verify_teacher(req.username, req.password)

    conn = get_db()
    existing = conn.execute(
        "SELECT * FROM courses WHERE id = ?", (course_id,)
    ).fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Course not found")

    conn.execute(
        "UPDATE courses SET title = ? WHERE id = ?",
        (req.title, course_id),
    )
    conn.commit()
    conn.close()
    return {"message": f"Course {course_id} updated", "title": req.title}


# ---- TEACHER ONLY: delete a course ----
@app.delete("/courses/{course_id}")
def delete_course(course_id: int, req: CourseDeleteRequest):
    verify_teacher(req.username, req.password)

    conn = get_db()
    existing = conn.execute(
        "SELECT * FROM courses WHERE id = ?", (course_id,)
    ).fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Course not found")

    conn.execute("DELETE FROM courses WHERE id = ?", (course_id,))
    conn.commit()
    conn.close()
    return {"message": f"Course {course_id} deleted"}
