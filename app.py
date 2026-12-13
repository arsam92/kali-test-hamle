#!/usr/bin/env python3
"""Kali Test Hamle Pro — deliberately vulnerable, private-lab web application."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from http.cookies import SimpleCookie
from pathlib import Path
import hashlib
import html
import ipaddress
import json
import os
import re
import secrets
import sqlite3
import time

HOST = os.environ.get("LAB_HOST", "127.0.0.1").strip()
PORT = int(os.environ.get("LAB_PORT", "5000"))
DB_PATH = Path(__file__).with_name("lab.db")
SESSION_TTL = 3600
PBKDF2_ROUNDS = 260000
SESSIONS = {}
LOGIN_FAILURES = {}

CSS = """
<style>
:root{color-scheme:dark;--bg:#080d18;--line:#263752;--cyan:#5be3ee;--pink:#ff77b7;--muted:#a9b8cc;--green:#73e0ae}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 12% 0%,#1a3152 0,transparent 35%),var(--bg);color:#edf4ff;font:15px/1.65 system-ui,Segoe UI,sans-serif}
main{width:min(1120px,93vw);margin:34px auto 70px}.top{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
h1{font-size:clamp(2rem,5vw,3rem);line-height:1.12;margin:12px 0;color:var(--cyan)}h2{font-size:1.45rem;margin:25px 0 12px}h3{margin:0 0 8px}
p{color:var(--muted)}a{color:var(--cyan)}.tag{display:inline-block;border:1px solid #8e3b63;color:#ffafd2;border-radius:20px;padding:4px 11px;font-size:.78rem}
.notice{padding:13px 17px;border:1px solid #946d31;background:#362811;border-radius:12px;color:#ffe2a6;margin:18px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:15px;margin-top:18px}
.card,.panel{background:linear-gradient(145deg,#17243a,#101827);border:1px solid var(--line);border-radius:15px;padding:18px;box-shadow:0 12px 30px #0003}
.card p{min-height:48px}.btn,button{display:inline-block;border:1px solid #286577;background:#15394a;color:#e8fbff;padding:9px 14px;border-radius:9px;text-decoration:none;font:inherit;cursor:pointer}
button.primary,.btn.primary{background:var(--cyan);color:#06151a;border-color:var(--cyan);font-weight:750}
label{display:block;margin:11px 0 5px;color:#c9d7e9}input,textarea{width:100%;padding:11px;border:1px solid #405573;background:#080f1c;color:white;border-radius:8px;font:inherit}
form{max-width:560px}small,.muted{color:#93a5bd}.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.result{border:1px solid var(--line);border-radius:12px;padding:15px;margin:14px 0;background:#0c1524}.good{color:var(--green)}
nav{display:flex;gap:14px;flex-wrap:wrap;padding:13px 0;border-bottom:1px solid var(--line)}.footer{margin-top:32px;border-top:1px solid var(--line);padding-top:16px;color:#8192aa;font-size:.88rem}
</style>
"""

def db_connect():
    db = sqlite3.connect(DB_PATH, timeout=5)
    db.row_factory = sqlite3.Row
    return db

def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS)
    return "pbkdf2_sha256$" + str(PBKDF2_ROUNDS) + "$" + salt.hex() + "$" + digest.hex()

def verify_password(password, encoded):
    try:
        algorithm, rounds, salt_hex, digest_hex = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                    bytes.fromhex(salt_hex), int(rounds))
        return secrets.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False

def migrate_legacy_db():
    if not DB_PATH.exists():
        return
    try:
        with sqlite3.connect(DB_PATH) as db:
            cols = [row[1] for row in db.execute("PRAGMA table_info(users)").fetchall()]
            if cols and "password_hash" not in cols:
                # The old database contained only fictional lab accounts; recreate it
                # so its legacy plaintext demo passwords are not retained.
                pass
            else:
                return
        DB_PATH.unlink(missing_ok=True)
        print("[lab] Recreated older training database using hashed-password schema.")
    except sqlite3.Error:
        DB_PATH.unlink(missing_ok=True)

def init_db():
    migrate_legacy_db()
    with db_connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE,
          password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user',
          email TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS products(
          id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL, price REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS private_notes(
          id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER NOT NULL,
          title TEXT NOT NULL, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS comments(
          id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL,
          body TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        """)
        if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            admin_password = secrets.token_urlsafe(18) + "A9!"
            cur = db.execute(
                "INSERT INTO users(username,password_hash,role,email) VALUES(?,?,?,?)",
                ("admin", hash_password(admin_password), "admin", "admin@kth.local"))
            admin_id = cur.lastrowid
            db.execute("INSERT INTO private_notes(owner_id,title,body) VALUES(?,?,?)",
                       (admin_id, "Administrator memo", "FLAG{single_hidden_access_control_issue}"))
            print("")
            print("============================================================")
            print("KALI TEST HAMLE PRO — ONE-TIME LAB ADMIN CREDENTIAL")
            print("Username: admin")
            print("Password: " + admin_password)
            print("Save this password locally; it is not shown in the website.")
            print("============================================================")
            print("")
        if db.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            db.executemany("INSERT INTO products VALUES(?,?,?,?)", [
                (1, "Kali Hoodie", "A black hoodie for the lab.", 24.50),
                (2, "Packet Mug", "A mug decorated with network symbols.", 9.99),
                (3, "Debug Keyboard", "A compact keyboard for debugging.", 49.00),
                (4, "Blue Team Notebook", "A notebook for security notes.", 5.50)])
        if db.execute("SELECT COUNT(*) FROM comments").fetchone()[0] == 0:
            db.execute("INSERT INTO comments(username,body) VALUES(?,?)",
                       ("System", "Welcome to the training community."))

def page(title, body):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>' + title + ' · Kali Test Hamle Pro</title>' + CSS +
            '</head><body><main>' + body +
            '<div class="footer">Kali Test Hamle Pro · Windows 10 / Kali private training range · synthetic data only</div>'
            '</main></body></html>')

def nav(user=None):
    links = ['<a href="/">Home</a>', '<a href="/products">Products</a>',
             '<a href="/search">Search</a>', '<a href="/community">Community</a>']
    if user:
        links += ['<a href="/dashboard">Dashboard</a>', '<a href="/profile">My profile</a>']
        if user["role"] == "admin":
            links.append('<a href="/admin">Admin console</a>')
        links.append('<form method="post" action="/logout" style="display:inline">'
                     '<input type="hidden" name="csrf" value="' + html.escape(user["_csrf"], quote=True) +
                     '"><button>Logout</button></form>')
    else:
        links += ['<a href="/login">Login</a>', '<a href="/register">Register</a>']
    return '<nav>' + ' '.join(links) + '</nav>'

class LabHandler(BaseHTTPRequestHandler):
    server_version = "KTH-Training-Range"
    sys_version = ""

    def version_string(self):
        return "KTH-Training-Range"

    def log_message(self, fmt, *args):
        print("[KTH] " + (fmt % args))

    def security_headers(self):
        return [
            ("X-Content-Type-Options", "nosniff"),
            ("Referrer-Policy", "no-referrer"),
            ("X-Frame-Options", "DENY"),
            ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
            ("Content-Security-Policy", "default-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; object-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"),
        ]

    def send_body(self, body, status=200, content_type="text/html; charset=utf-8", extra_headers=None):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for key, value in self.security_headers() + (extra_headers or []):
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def send_page(self, title, body, status=200, extra_headers=None):
        self.send_body(page(title, body), status, extra_headers=extra_headers)

    def redirect(self, location, extra_headers=None):
        self.send_response(303)
        self.send_header("Location", location)
        self.send_header("Cache-Control", "no-store")
        for key, value in self.security_headers() + (extra_headers or []):
            self.send_header(key, value)
        self.end_headers()

    def set_cookie(self, token):
        return ("Set-Cookie", "sid=" + token + "; Path=/; HttpOnly; SameSite=Strict; Max-Age=" + str(SESSION_TTL))

    def clear_cookie(self):
        return ("Set-Cookie", "sid=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0")

    def get_session(self, create=False):
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
            morsel = jar.get("sid")
            token = morsel.value if morsel else ""
        except Exception:
            token = ""
        session = SESSIONS.get(token)
        if session and session["expires"] > time.time():
            session["expires"] = time.time() + SESSION_TTL
            return token, session, False
        if session:
            SESSIONS.pop(token, None)
        if not create:
            return "", None, False
        token = secrets.token_urlsafe(32)
        session = {"user": None, "csrf": secrets.token_urlsafe(24), "expires": time.time() + SESSION_TTL}
        SESSIONS[token] = session
        return token, session, True

    def current_user(self):
        _, session, _ = self.get_session(False)
        return session["user"] if session else None

    def require_csrf(self, session, form):
        supplied = form.get("csrf", [""])[0]
        return bool(session and secrets.compare_digest(supplied, session["csrf"]))

    def form_data(self):
        length = min(int(self.headers.get("Content-Length", "0") or "0"), 16000)
        raw = self.rfile.read(length).decode("utf-8", "replace")
        return parse_qs(raw, keep_blank_values=True)

    def csrf_field(self, session):
        return '<input type="hidden" name="csrf" value="' + html.escape(session["csrf"], quote=True) + '">'

    def fail_page(self, title, message, status=400):
        return self.send_page(title, '<h1>' + html.escape(title) + '</h1><p>' + html.escape(message) + '</p><p><a href="/">Home</a></p>', status)

    def do_GET(self):
        parsed = urlparse(self.path)
        q = parse_qs(parsed.query, keep_blank_values=True)
        path = parsed.path
        user = self.current_user()

        if path == "/":
            body = ('<div class="top"><div><small>PERSONAL WEB SECURITY RANGE</small>'
                    '<h1>KALI TEST HAMLE PRO</h1><p>A full website-style target hosted on Windows 10 and assessed from Kali Linux.</p></div>'
                    '<span class="tag">PRIVATE VMNET1 LAB</span></div>'
                    '<div class="notice"><b>Authorized training target:</b> fictional data only. Keep the vulnerable server on VMware Host-only. Never publish or expose it to the public internet.</div>' +
                    nav(user) + '<h2>Website</h2><div class="grid">' +
                    '<article class="card"><h3>Member area</h3><p>Register, sign in, manage a profile and use the dashboard.</p><a class="btn" href="/register">Create account</a></article>' +
                    '<article class="card"><h3>Product catalogue</h3><p>Browse fictional products and use the search feature.</p><a class="btn" href="/products">Browse products</a></article>' +
                    '<article class="card"><h3>Community</h3><p>Read and write training messages.</p><a class="btn" href="/community">Open community</a></article>' +
                    '<article class="card"><h3>Admin area</h3><p>A separate role-protected management panel.</p><a class="btn" href="/login">Administrator sign-in</a></article>' +
                    '</div><h2>Lab rules</h2><div class="panel"><p>Use your own Kali VM and this Windows 10 target only. The site has one deliberately planted, subtle access-control flaw. Other application controls are intended to behave securely.</p><p class="muted">Server status: online · data: fictional · scope: private VMnet1</p></div>')
            return self.send_body(page("Home", body))

        if path == "/health":
            return self.send_body(json.dumps({"app":"Kali Test Hamle Pro","status":"up","environment":"private-lab"}, indent=2),
                                  content_type="application/json; charset=utf-8")

        if path == "/login" or path == "/register":
            token, session, new = self.get_session(True)
            cookie = [self.set_cookie(token)] if new else None
            if path == "/login":
                body = ('<a href="/">← Home</a><h1>Member login</h1><form method="post" action="/login">' +
                        self.csrf_field(session) +
                        '<label>Username</label><input name="username" autocomplete="username" required maxlength="32">'
                        '<label>Password</label><input name="password" type="password" autocomplete="current-password" required>'
                        '<button class="primary">Sign in</button></form><p>No account? <a href="/register">Register here</a>.</p>')
                return self.send_page("Login", body, extra_headers=cookie)
            body = ('<a href="/">← Home</a><h1>Create account</h1><form method="post" action="/register">' +
                    self.csrf_field(session) +
                    '<label>Username</label><input name="username" minlength="3" maxlength="32" required>'
                    '<label>Email</label><input name="email" type="email" maxlength="120" required>'
                    '<label>Password</label><input name="password" type="password" minlength="12" required>'
                    '<button class="primary">Create account</button></form>')
            return self.send_page("Register", body, extra_headers=cookie)

        if path == "/dashboard":
            if not user:
                return self.redirect("/login")
            _, session, _ = self.get_session(False)
            body = (nav(user) + '<h1>Member dashboard</h1><div class="panel"><p>Signed in as <b>' +
                    html.escape(user["username"]) + '</b></p><p>Role: <b>' + html.escape(user["role"]) +
                    '</b></p><p>Email: <b>' + html.escape(user["email"]) + '</b></p></div>'
                    '<h2>Account settings</h2><form method="post" action="/account/email">' +
                    self.csrf_field(session) +
                    '<label>Update email</label><input name="email" type="email" maxlength="120" required>'
                    '<button>Save email</button></form>')
            return self.send_page("Dashboard", body)

        if path == "/admin":
            if not user:
                return self.redirect("/login")
            if user["role"] != "admin":
                return self.fail_page("Forbidden", "Administrator role required.", 403)
            body = nav(user) + '<h1>Admin console</h1><div class="panel"><h2>Training administration</h2><p>System status: operational</p><p>Registered members are synthetic lab records.</p><p class="good">Administrator authentication confirmed.</p></div>'
            return self.send_page("Admin console", body)

        if path == "/profile":
            if not user:
                return self.redirect("/login")
            body = nav(user) + '<h1>My profile</h1><div class="panel"><p>Username: <b>' + html.escape(user["username"]) + '</b></p><p>Email: <b>' + html.escape(user["email"]) + '</b></p><p>Role: <b>' + html.escape(user["role"]) + '</b></p></div>'
            return self.send_page("My profile", body)

        if path == "/products":
            with db_connect() as db:
                rows = db.execute("SELECT id,name,description,price FROM products ORDER BY id").fetchall()
            rendered = "".join('<div class="result"><b>' + html.escape(row["name"]) + '</b><p>' +
                               html.escape(row["description"]) + '</p><small>USD ' + format(row["price"], ".2f") +
                               '</small></div>' for row in rows)
            return self.send_page("Products", nav(user) + '<h1>Product catalogue</h1>' + rendered)

        if path == "/search":
            term = q.get("q", [""])[0][:100]
            with db_connect() as db:
                rows = db.execute("SELECT id,name,description,price FROM products WHERE name LIKE ? ORDER BY id",
                                  ("%" + term + "%",)).fetchall()
            rendered = "".join('<div class="result"><b>' + html.escape(row["name"]) + '</b> — ' +
                               html.escape(row["description"]) + ' <small>USD ' +
                               format(row["price"], ".2f") + '</small></div>' for row in rows)
            body = nav(user) + '<h1>Product search</h1><form method="get"><label>Search products</label><input name="q" value="' + html.escape(term, quote=True) + '"><button>Search</button></form>' + (rendered or '<p>No products found.</p>')
            return self.send_page("Search", body)

        if path == "/community":
            with db_connect() as db:
                rows = db.execute("SELECT username,body,created_at FROM comments ORDER BY id DESC LIMIT 50").fetchall()
            rendered = "".join('<div class="result"><b>' + html.escape(row["username"]) + '</b><small> · ' +
                               html.escape(row["created_at"]) + '</small><p>' +
                               html.escape(row["body"]) + '</p></div>' for row in rows)
            token, session, new = self.get_session(True)
            cookie = [self.set_cookie(token)] if new else None
            name = html.escape(user["username"], quote=True) if user else "Guest"
            body = nav(user) + '<h1>Community board</h1><form method="post" action="/community">' + self.csrf_field(session) + '<label>Display name</label><input name="username" maxlength="32" value="' + name + '"><label>Message</label><textarea name="body" rows="3" maxlength="500" required></textarea><button class="primary">Post message</button></form>' + rendered
            return self.send_page("Community", body, extra_headers=cookie)

        if path == "/robots.txt":
            return self.send_body("User-agent: *\nDisallow:\n", content_type="text/plain; charset=utf-8")

        # The single intentionally planted flaw is an object-ownership check omitted
        # on one authenticated API resource. It is intentionally not linked in the UI.
        match = re.fullmatch(r"/api/v1/members/([0-9]+)/memo", path)
        if match:
            if not user:
                return self.send_body(json.dumps({"error":"authentication_required"}), 401,
                                      "application/json; charset=utf-8")
            target_id = int(match.group(1))
            # INTENTIONAL LAB FLAW: missing check that target_id equals user["id"].
            with db_connect() as db:
                row = db.execute("SELECT title,body FROM private_notes WHERE owner_id=? LIMIT 1",
                                 (target_id,)).fetchone()
            if not row:
                return self.send_body(json.dumps({"error":"not_found"}), 404,
                                      "application/json; charset=utf-8")
            return self.send_body(json.dumps({"title":row["title"],"memo":row["body"]}, indent=2),
                                  content_type="application/json; charset=utf-8")

        return self.fail_page("Not found", "Route not found.", 404)

    def do_POST(self):
        path = urlparse(self.path).path
        form = self.form_data()
        token, session, created = self.get_session(False)

        if path in ("/register", "/login", "/community", "/account/email", "/logout"):
            if not session or not self.require_csrf(session, form):
                return self.fail_page("Request rejected", "The form token is missing or invalid. Reload the page and try again.", 403)

        if path == "/register":
            username = form.get("username", [""])[0].strip()
            email = form.get("email", [""])[0].strip()
            password = form.get("password", [""])[0]
            if not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", username):
                return self.fail_page("Registration error", "Use 3–32 letters, numbers, dot, underscore or hyphen.", 400)
            if len(password) < 12 or len(password) > 128 or "@" not in email or len(email) > 120:
                return self.fail_page("Registration error", "Use a 12-character password and a valid email address.", 400)
            try:
                with db_connect() as db:
                    cur = db.execute("INSERT INTO users(username,password_hash,role,email) VALUES(?,?,?,?)",
                                     (username, hash_password(password), "user", email))
                    user_id = cur.lastrowid
                    db.execute("INSERT INTO private_notes(owner_id,title,body) VALUES(?,?,?)",
                               (user_id, "Private member memo", "This is a fictional private note for the lab account."))
                return self.redirect("/login")
            except sqlite3.IntegrityError:
                return self.fail_page("Registration error", "That username is already registered.", 409)

        if path == "/login":
            username = form.get("username", [""])[0][:32]
            password = form.get("password", [""])[0][:128]
            ip = self.client_address[0]
            now = time.time()
            attempts = [stamp for stamp in LOGIN_FAILURES.get(ip, []) if now - stamp < 300]
            if len(attempts) >= 8:
                return self.fail_page("Login temporarily limited", "Too many failed sign-in attempts. Wait five minutes.", 429)
            with db_connect() as db:
                row = db.execute("SELECT id,username,password_hash,role,email FROM users WHERE username=?",
                                 (username,)).fetchone()
            if not row or not verify_password(password, row["password_hash"]):
                attempts.append(now)
                LOGIN_FAILURES[ip] = attempts
                return self.fail_page("Login rejected", "Username or password is incorrect.", 401)
            LOGIN_FAILURES.pop(ip, None)
            if token:
                SESSIONS.pop(token, None)
            new_token = secrets.token_urlsafe(32)
            new_session = {
                "user": {"id":row["id"], "username":row["username"], "role":row["role"], "email":row["email"]},
                "csrf": secrets.token_urlsafe(24),
                "expires": time.time() + SESSION_TTL
            }
            SESSIONS[new_token] = new_session
            return self.redirect("/dashboard", [self.set_cookie(new_token)])

        if path == "/community":
            username = form.get("username", ["Guest"])[0][:32]
            body = form.get("body", [""])[0][:500]
            if not body.strip():
                return self.fail_page("Comment error", "Message cannot be empty.", 400)
            with db_connect() as db:
                db.execute("INSERT INTO comments(username,body) VALUES(?,?)", (username, body))
            return self.redirect("/community")

        if path == "/account/email":
            user = session["user"] if session else None
            if not user:
                return self.redirect("/login")
            email = form.get("email", [""])[0][:120]
            if "@" not in email:
                return self.fail_page("Account update", "Enter a valid email address.", 400)
            with db_connect() as db:
                db.execute("UPDATE users SET email=? WHERE id=?", (email, user["id"]))
            user["email"] = email
            return self.redirect("/dashboard")

        if path == "/logout":
            if token:
                SESSIONS.pop(token, None)
            return self.redirect("/", [self.clear_cookie()])

        return self.fail_page("Not found", "Route not found.", 404)

def main():
    try:
        bind_ip = ipaddress.ip_address(HOST)
    except ValueError:
        raise SystemExit("LAB_HOST must be an IP address assigned to this machine.")
    if bind_ip.is_unspecified or bind_ip.is_multicast or bind_ip.is_link_local:
        raise SystemExit("Refusing wildcard, multicast, or link-local bind addresses.")
    if not (bind_ip.is_loopback or bind_ip.is_private):
        raise SystemExit("Refusing non-private bind address.")
    if not (1 <= PORT <= 65535):
        raise SystemExit("LAB_PORT must be between 1 and 65535.")
    init_db()
    server = ThreadingHTTPServer((HOST, PORT), LabHandler)
    print("=" * 60)
    print("KALI TEST HAMLE PRO — ONE INTENTIONAL ACCESS-CONTROL FLAW")
    print("Open: http://" + HOST + ":" + str(PORT))
    print("Private loopback/VMnet1 only. Stop with Ctrl+C.")
    print("=" * 60)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping lab...")
    finally:
        server.server_close()

if __name__ == "__main__":
    main()
