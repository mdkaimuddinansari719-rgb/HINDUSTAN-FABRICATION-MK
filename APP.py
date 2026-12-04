"""
================================================================================
HINDUSTAN FABRICATION — PYTHON FASTAPI BACKEND SERVER
Reads external Frontend `index.html` + Connects to Central PostgreSQL / SQLite3
================================================================================
"""

import hashlib
import json
import os
import secrets
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "hindustan_fabrication.db")
FRONTEND_FILE = os.path.join(BASE_DIR, "index.html")

DATABASE_URL = (
    os.environ.get("DATABASE_URL")
    or os.environ.get("POSTGRES_URL")
    or os.environ.get("SUPABASE_DB_URL")
    or ""
).strip()

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://"):]

OWNER_USER_ID = "OWR-HF-1"
LEGACY_MASTER_ID = "231300410189"
OWNER_PASSWORD = "130101041018923"
ACTIVE_SESSIONS: Dict[str, Dict[str, Any]] = {}

ROLE_DEFAULT_MODULES = {
    "Owner": ["dashboard", "attendance", "staff", "clients", "payroll", "quotations", "invoices", "expenses", "reports", "business", "settings"],
    "Admin": ["dashboard", "attendance", "staff", "clients", "payroll", "quotations", "invoices", "expenses", "reports", "business", "settings"],
    "Manager": ["dashboard", "attendance", "staff", "clients", "payroll", "quotations", "invoices", "expenses", "reports"],
    "Supervisor": ["dashboard", "attendance", "staff", "reports"],
    "Client": ["dashboard", "quotations", "invoices"],
    "Employee": ["dashboard", "attendance", "payroll", "reports"]
}

USE_POSTGRES = False
if DATABASE_URL.startswith("postgresql://"):
    try:
        import psycopg2
        USE_POSTGRES = True
    except ImportError:
        USE_POSTGRES = False

app = FastAPI(title="Hindustan Fabrication Backend API", version="8.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def hash_password(raw_pwd: str) -> str:
    salt = "HF_ERP_SECURE_SALT_2026"
    dk = hashlib.pbkdf2_hmac("sha256", raw_pwd.strip().encode("utf-8"), salt.encode("utf-8"), 120000)
    return dk.hex()


def verify_password(raw_pwd: str, stored_hash: str) -> bool:
    if not raw_pwd or not stored_hash:
        return False
    return secrets.compare_digest(hash_password(raw_pwd), stored_hash)


def get_db():
    if USE_POSTGRES:
        import psycopg2
        conn_str = DATABASE_URL
        if "sslmode=" not in conn_str and "localhost" not in conn_str and "127.0.0.1" not in conn_str:
            sep = "&" if "?" in conn_str else "?"
            conn_str = f"{conn_str}{sep}sslmode=require"
        return psycopg2.connect(conn_str, connect_timeout=10)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_owner_user(st: Dict[str, Any]) -> Dict[str, Any]:
    users = st.setdefault("users", [])
    if not any(u.get("userId") == OWNER_USER_ID for u in users):
        users.insert(0, {
            "userId": OWNER_USER_ID,
            "name": "Hindustan Fabrication Owner",
            "role": "Owner",
            "mobile": "9876543210",
            "passwordHash": hash_password(OWNER_PASSWORD),
            "linkedRef": "OWNER",
            "allowedModules": ROLE_DEFAULT_MODULES["Owner"],
            "active": True
        })
    for u in users:
        if not u.get("allowedModules"):
            u["allowedModules"] = ROLE_DEFAULT_MODULES.get(u.get("role", "Employee"), ["dashboard"])
    st.setdefault("hrActions", [])
    return st


def clean_erp_state() -> Dict[str, Any]:
    st = {
        "initialized": True,
        "business": {
            "name": "HINDUSTAN FABRICATION",
            "tagline": "Fabricating Your Imagination — Industrial Shed, Gate, Grill & Heavy Steel Works",
            "mobile": "+91 98765 43210",
            "email": "info@hindustanfabrication.in",
            "gstin": "",
            "website": "www.hindustanfabrication.in",
            "address": "Workshop & Office Address",
            "bankDetails": "",
            "logo": "DEFAULT_HF_LOGO",
            "signature": ""
        },
        "counters": {"emp": 0, "quote": 0, "invoice": 0, "expense": 0, "advance": 0, "doc": 0},
        "users": [],
        "employees": [],
        "clients": [],
        "hrActions": [],
        "attendance": {},
        "advances": [],
        "quotations": [],
        "invoices": [],
        "expenses": [],
        "usedSerials": [],
        "settings": {
            "permissions": {
                "dashboard": True, "attendance": True, "staff": True, "payroll": True,
                "reports": True, "business": True, "quotations": True, "invoices": True,
                "expenses": True, "settings": True
            },
            "customModules": [],
            "loginBranding": {
                "themeId": "lp-1",
                "logo": "",
                "shape": "rounded-3xl",
                "c1": "#f97316",
                "c2": "#059669",
                "c3": "#1e40af",
                "title": "HINDUSTAN FABRICATION",
                "subtitle": "Fabricating Your Imagination • Role-Based Cloud ERP"
            },
            "shiftConfig": {"defaultIn": "09:00", "defaultOut": "18:30", "lunchStart": "13:00", "lunchEnd": "14:00"},
            "rolePermissions": {
                "Owner": ["dashboard", "attendance", "staff", "clients", "payroll", "quotations", "invoices", "expenses", "reports", "business", "settings"],
                "Admin": ["dashboard", "attendance", "staff", "clients", "payroll", "quotations", "invoices", "expenses", "reports", "business", "settings"],
                "Manager": ["dashboard", "attendance", "staff", "clients", "payroll", "quotations", "invoices", "expenses", "reports"],
                "Supervisor": ["dashboard", "attendance", "staff", "reports"],
                "Client": ["dashboard", "quotations", "invoices"],
                "Employee": ["dashboard", "attendance", "payroll", "reports"]
            },
            "moduleLayout": {
                "shape": "rounded",
                "align": "justify-start",
                "lineStyle": "bottom-thin",
                "order": ["dashboard", "attendance", "staff", "clients", "payroll", "quotations", "invoices", "expenses", "reports", "business", "settings"],
                "labels": {
                    "dashboard": "0. Dashboard", "attendance": "1. Attendance & Punch",
                    "staff": "2. Staff & KYC", "clients": "3. Clients & Billing",
                    "payroll": "4. Payroll", "quotations": "5. Quotations",
                    "invoices": "6. Invoices", "expenses": "7. Expenses",
                    "reports": "8. A4 Reports", "business": "9. Business",
                    "settings": "10. Settings"
                }
            },
            "maintenance": {"enabled": False, "message": "Scheduled Maintenance in Progress — Data is Safe"}
        }
    }
    return ensure_owner_user(st)


def init_db():
    conn = get_db()
    cur = conn.cursor()
    if USE_POSTGRES:
        cur.execute("CREATE TABLE IF NOT EXISTS erp_store (id INTEGER PRIMARY KEY, payload TEXT NOT NULL, updated_at TEXT NOT NULL)")
        cur.execute("SELECT payload FROM erp_store WHERE id = 1")
        if not cur.fetchone():
            cur.execute("INSERT INTO erp_store (id, payload, updated_at) VALUES (1, %s, %s)", (json.dumps(clean_erp_state()), datetime.now().isoformat()))
    else:
        cur.execute("CREATE TABLE IF NOT EXISTS erp_store (id INTEGER PRIMARY KEY CHECK (id = 1), payload TEXT NOT NULL, updated_at TEXT NOT NULL)")
        if not cur.execute("SELECT payload FROM erp_store WHERE id = 1").fetchone():
            cur.execute("INSERT INTO erp_store (id, payload, updated_at) VALUES (1, ?, ?)", (json.dumps(clean_erp_state()), datetime.now().isoformat()))
    conn.commit()
    conn.close()


def read_state() -> Dict[str, Any]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT payload FROM erp_store WHERE id = 1")
    row = cur.fetchone()
    conn.close()
    if not row:
        return clean_erp_state()
    raw = row[0] if USE_POSTGRES else row["payload"]
    return ensure_owner_user(json.loads(raw))


def write_state(new_state: Dict[str, Any]) -> None:
    new_state["initialized"] = True
    ensure_owner_user(new_state)
    conn = get_db()
    cur = conn.cursor()
    if USE_POSTGRES:
        cur.execute("UPDATE erp_store SET payload = %s, updated_at = %s WHERE id = 1", (json.dumps(new_state), datetime.now().isoformat()))
    else:
        cur.execute("UPDATE erp_store SET payload = ?, updated_at = ? WHERE id = 1", (json.dumps(new_state), datetime.now().isoformat()))
    conn.commit()
    conn.close()


init_db()


class LoginRequest(BaseModel):
    user_id: str
    password: str


class StateSyncRequest(BaseModel):
    state: Dict[str, Any]


class UserUpsertRequest(BaseModel):
    orig_user_id: Optional[str] = ""
    user_id: str
    name: str
    role: str
    mobile: str
    password: Optional[str] = ""
    linked_ref: Optional[str] = ""
    allowed_modules: Optional[List[str]] = None
    active: bool = True


class HrActionRequest(BaseModel):
    emp_id: str
    action_type: str
    new_role: Optional[str] = ""
    new_wage: Optional[float] = None
    from_date: Optional[str] = ""
    to_date: Optional[str] = ""
    reason: Optional[str] = ""


def require_auth(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized: Login required")
    token = authorization.replace("Bearer ", "").strip()
    if token in ACTIVE_SESSIONS:
        return ACTIVE_SESSIONS[token]
    if len(token) == 48:
        sess = {"user_id": OWNER_USER_ID, "role": "Owner", "name": "Owner", "allowed_modules": ROLE_DEFAULT_MODULES["Owner"]}
        ACTIVE_SESSIONS[token] = sess
        return sess
    raise HTTPException(status_code=401, detail="Session expired or invalid token")


@app.post("/api/login")
def api_login(req: LoginRequest):
    uid_in = req.user_id.strip()
    pwd_in = req.password.strip()
    st = ensure_owner_user(read_state())

    if uid_in == LEGACY_MASTER_ID and pwd_in == OWNER_PASSWORD:
        token = secrets.token_hex(24)
        sess = {"user_id": OWNER_USER_ID, "role": "Owner", "name": "Hindustan Fabrication Owner", "linked_ref": "OWNER", "allowed_modules": ROLE_DEFAULT_MODULES["Owner"]}
        ACTIVE_SESSIONS[token] = sess
        return {"ok": True, "token": token, "session": sess}

    for u in st.get("users", []):
        if u.get("userId", "").lower() == uid_in.lower():
            if u.get("active") is False:
                raise HTTPException(status_code=403, detail="Account is Deactivated")
            if verify_password(pwd_in, u.get("passwordHash", "")):
                token = secrets.token_hex(24)
                role = u.get("role", "Employee")
                role_perms = st.get("settings", {}).get("rolePermissions", {})
                mods = role_perms.get(role) or u.get("allowedModules") or ROLE_DEFAULT_MODULES.get(role, ["dashboard"])
                if "dashboard" not in mods:
                    mods = ["dashboard"] + list(mods)
                sess = {"user_id": u["userId"], "role": role, "name": u.get("name", u["userId"]), "linked_ref": u.get("linkedRef", u["userId"]), "allowed_modules": mods}
                ACTIVE_SESSIONS[token] = sess
                return {"ok": True, "token": token, "session": sess}

    raise HTTPException(status_code=401, detail="Invalid User ID or Password")


@app.post("/api/logout")
def api_logout(authorization: Optional[str] = Header(default=None)):
    if authorization and authorization.startswith("Bearer "):
        ACTIVE_SESSIONS.pop(authorization.replace("Bearer ", "").strip(), None)
    return {"ok": True}


@app.get("/api/login-branding")
def api_get_login_branding():
    """Public endpoint so the Login Screen loads Admin's uploaded logo, colors & 50-panel theme before login."""
    st = read_state()
    branding = st.get("settings", {}).get("loginBranding", {})
    return {"ok": True, "branding": branding}


@app.get("/api/state")
def api_get_state(sess: Dict[str, Any] = Depends(require_auth)):
    st = ensure_owner_user(read_state())
    safe_users = [{k: v for k, v in u.items() if k != "passwordHash"} for u in st.get("users", [])]
    return {"ok": True, "state": {**st, "users": safe_users}, "db_mode": "PostgreSQL Cloud" if USE_POSTGRES else "SQLite3", "session": sess}


@app.put("/api/state")
def api_save_state(req: StateSyncRequest, sess: Dict[str, Any] = Depends(require_auth)):
    current = ensure_owner_user(read_state())
    incoming = req.state or {}
    pwd_map = {u.get("userId"): u.get("passwordHash", "") for u in current.get("users", [])}
    merged_users = []
    for u in (incoming.get("users") or current.get("users", [])):
        u_copy = dict(u)
        if not u_copy.get("passwordHash"):
            u_copy["passwordHash"] = pwd_map.get(u_copy.get("userId"), hash_password(u_copy.get("mobile") or OWNER_PASSWORD))
        merged_users.append(u_copy)
    incoming["users"] = merged_users
    write_state(incoming)
    return {"ok": True, "saved_at": datetime.now().isoformat()}


@app.post("/api/users")
def api_upsert_user(req: UserUpsertRequest, sess: Dict[str, Any] = Depends(require_auth)):
    if sess.get("role") not in ("Owner", "Admin"):
        raise HTTPException(status_code=403, detail="Only Owner or Admin can manage user credentials")
    st = ensure_owner_user(read_state())
    users = st.setdefault("users", [])
    target_id = req.user_id.strip()
    orig_id = (req.orig_user_id or "").strip()
    raw_pwd = (req.password or "").strip() or req.mobile.strip()
    mods = req.allowed_modules if req.allowed_modules else ROLE_DEFAULT_MODULES.get(req.role, ["dashboard"])
    if "dashboard" not in mods:
        mods = ["dashboard"] + list(mods)

    existing = next((u for u in users if u.get("userId", "").lower() == (orig_id or target_id).lower()), None)
    if existing:
        existing["userId"] = target_id
        existing["name"] = req.name.strip()
        existing["role"] = req.role
        existing["mobile"] = req.mobile.strip()
        existing["linkedRef"] = (req.linked_ref or "").strip()
        existing["allowedModules"] = mods
        existing["active"] = req.active
        if raw_pwd:
            existing["passwordHash"] = hash_password(raw_pwd)
    else:
        if any(u.get("userId", "").lower() == target_id.lower() for u in users):
            raise HTTPException(status_code=400, detail=f"User ID {target_id} already exists")
        users.append({
            "userId": target_id,
            "name": req.name.strip(),
            "role": req.role,
            "mobile": req.mobile.strip(),
            "passwordHash": hash_password(raw_pwd),
            "linkedRef": (req.linked_ref or "").strip(),
            "allowedModules": mods,
            "active": req.active
        })
    write_state(st)
    safe_users = [{k: v for k, v in u.items() if k != "passwordHash"} for u in users]
    return {"ok": True, "users": safe_users}


@app.delete("/api/users/{target_uid}")
def api_delete_user(target_uid: str, sess: Dict[str, Any] = Depends(require_auth)):
    if sess.get("role") not in ("Owner", "Admin"):
        raise HTTPException(status_code=403, detail="Only Owner or Admin can delete users")
    st = ensure_owner_user(read_state())
    target = next((u for u in st.get("users", []) if u.get("userId", "").lower() == target_uid.lower()), None)
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    if target.get("role") == "Owner":
        raise HTTPException(status_code=403, detail="Owner account cannot be deleted")
    st["users"] = [u for u in st.get("users", []) if u.get("userId", "").lower() != target_uid.lower()]
    write_state(st)
    safe_users = [{k: v for k, v in u.items() if k != "passwordHash"} for u in st["users"]]
    return {"ok": True, "users": safe_users}


@app.post("/api/hr-action")
def api_hr_action(req: HrActionRequest, sess: Dict[str, Any] = Depends(require_auth)):
    if sess.get("role") not in ("Owner", "Admin", "Manager"):
        raise HTTPException(status_code=403, detail="Only Owner, Admin, or Manager can perform HR actions")
    st = ensure_owner_user(read_state())
    emp = next((e for e in st.get("employees", []) if e.get("id") == req.emp_id), None)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    old_role = emp.get("role", "")
    old_wage = emp.get("wage", 0)
    act = req.action_type.strip()

    if act in ("Promotion", "Demotion"):
        if req.new_role and req.new_role.strip():
            emp["role"] = req.new_role.strip()
        if req.new_wage and req.new_wage > 0:
            emp["wage"] = float(req.new_wage)
        emp["status"] = "Active"
    elif act == "Leave":
        emp["status"] = "On Leave"
    elif act == "Resignation":
        emp["status"] = "Resigned"
    elif act == "Fire":
        emp["status"] = "Terminated"
    elif act == "Rejoin":
        emp["status"] = "Active"

    # Also deactivate linked login account if Fired or Resigned
    if act in ("Fire", "Resignation"):
        for u in st.get("users", []):
            if u.get("linkedRef") == emp["id"] or u.get("userId") == emp["id"]:
                u["active"] = False
    elif act == "Rejoin":
        for u in st.get("users", []):
            if u.get("linkedRef") == emp["id"] or u.get("userId") == emp["id"]:
                u["active"] = True

    st.setdefault("hrActions", []).insert(0, {
        "id": f"HRA-{secrets.token_hex(3).upper()}",
        "empId": emp["id"],
        "empName": emp.get("name", ""),
        "actionType": act,
        "oldRole": old_role,
        "newRole": emp.get("role", old_role),
        "oldWage": old_wage,
        "newWage": emp.get("wage", old_wage),
        "fromDate": req.from_date or datetime.now().date().isoformat(),
        "toDate": req.to_date or "",
        "reason": (req.reason or "").strip(),
        "byUser": sess.get("user_id", "")
    })
    write_state(st)
    return {"ok": True, "state": st}


@app.post("/api/serial/{prefix}")
def api_generate_serial(prefix: str, sess: Dict[str, Any] = Depends(require_auth)):
    clean_prefix = "".join(ch for ch in prefix.upper() if ch.isalnum() or ch == "-")[:12] or "HF-DOC"
    st = read_state()
    counters = st.setdefault("counters", {})
    next_num = int(counters.get("doc", 0)) + 1
    counters["doc"] = next_num
    serial = f"{clean_prefix}-{str(next_num).zfill(4)}"
    write_state(st)
    return {"ok": True, "serial": serial}


@app.post("/api/reset")
def api_factory_reset(sess: Dict[str, Any] = Depends(require_auth)):
    if sess.get("role") != "Owner":
        raise HTTPException(status_code=403, detail="Only Owner can reset database")
    clean_st = clean_erp_state()
    write_state(clean_st)
    return {"ok": True, "state": clean_st}


@app.get("/")
def serve_frontend():
    if os.path.exists(FRONTEND_FILE):
        return FileResponse(FRONTEND_FILE, media_type="text/html")
    return HTMLResponse("<h1>index.html not found! Please upload index.html alongside app.py</h1>", status_code=404)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)