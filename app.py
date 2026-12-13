#!/usr/bin/env python3
"""Kali Test Hamle Pro — intentionally vulnerable, private-lab web app."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from http.cookies import SimpleCookie
from pathlib import Path
import html
import ipaddress
import json
import os
import secrets
import sqlite3

HOST = os.environ.get("LAB_HOST", "127.0.0.1").strip()
PORT = int(os.environ.get("LAB_PORT", "5000"))
DB_PATH = Path(__file__).with_name("lab.db")
SESSIONS = {}

CSS = """
<style>
:root{color-scheme:dark;--bg:#080d18;--panel:#111a2b;--line:#263752;--cyan:#5be3ee;--pink:#ff77b7;--muted:#a9b8cc;--green:#73e0ae}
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
table{width:100%;border-collapse:collapse;margin:15px 0}td,th{text-align:left;padding:9px;border-bottom:1px solid var(--line)}
pre,code{background:#080f1c;border:1px solid #253651;border-radius:8px;padding:3px 6px;overflow-wrap:anywhere}pre{padding:14px;overflow:auto}
.result{border:1px solid var(--line);border-radius:12px;padding:15px;margin:14px 0;background:#0c1524}.good{color:var(--green)}
nav{display:flex;gap:14px;flex-wrap:wrap;padding:13px 0;border-bottom:1px solid var(--line)}.footer{margin-top:32px;border-top:1px solid var(--line);padding-top:16px;color:#8192aa;font-size:.88rem}
</style>
"""

def db_connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db

def init_db():
    with db_connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE,
          password TEXT NOT NULL, role TEXT NOT NULL, email TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT NOT NULL,
          description TEXT NOT NULL, price REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL,
          title TEXT NOT NULL, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY, username TEXT NOT NULL,
          body TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        """)
        columns = [row["name"] for row in db.execute("PRAGMA table_info(users)").fetchall()]
        if "email" not in columns:
            db.execute("ALTER TABLE users ADD COLUMN email TEXT DEFAULT ''")
        if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            db.executemany("INSERT INTO users(id,username,password,role,email) VALUES(?,?,?,?,?)", [
                (1, "admin", "lab-admin-pass-123", "admin", "admin@kth.local"),
                (2, "sara", "sara-demo-pass", "user", "sara@kth.local"),
                (3, "guest", "guest-demo-pass", "user", "guest@kth.local")])
        if db.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            db.executemany("INSERT INTO products VALUES(?,?,?,?)", [
                (1, "Kali Hoodie", "A black hoodie for the lab.", 24.50),
                (2, "Packet Mug", "A mug decorated with network symbols.", 9.99),
                (3, "Debug Keyboard", "A compact keyboard for debugging.", 49.00),
                (4, "Blue Team Notebook", "A notebook for security notes.", 5.50)])
        if db.execute("SELECT COUNT(*) FROM notes").fetchone()[0] == 0:
            db.executemany("INSERT INTO notes VALUES(?,?,?,?)", [
                (1, 1, "Admin note", "FLAG{idor_read_admin_note} — admin-only lab note."),
                (2, 2, "Sara's note", "Remember to review the access-control checklist."),
                (3, 3, "Guest note", "A demo note belonging to the guest user.")])
        if db.execute("SELECT COUNT(*) FROM comments").fetchone()[0] == 0:
            db.execute("INSERT INTO comments(username,body) VALUES(?,?)",
                       ("System", "Welcome to the intentionally vulnerable comment board."))

def page(title, body):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>' + title + ' · Kali Test Hamle Pro</title>' + CSS +
            '</head><body><main>' + body +
            '<div class="footer">Kali Test Hamle Pro · Windows/Kali private training range · synthetic data only</div>'
            '</main></body></html>')

def card(title, description, href, label="Open"):
    return ('<article class="card"><h3>' + title + '</h3><p>' + description +
            '</p><a class="btn" href="' + href + '">' + label + ' →</a></article>')

class LabHandler(BaseHTTPRequestHandler):
    server_version = "KTH-Pro-Lab/2.0"

    def log_message(self, fmt, *args):
        print("[KTH] " + (fmt % args))

    def send_body(self, body, status=200, content_type="text/html; charset=utf-8", extra_headers=None):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        # Intentionally incomplete security headers/cookie attributes for scanner practice.
        for key, value in (extra_headers or []):
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def send_page(self, title, body, status=200, extra_headers=None):
        self.send_body(page(title, body), status, extra_headers=extra_headers)

    def redirect(self, location, extra_headers=None):
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra_headers or []):
            self.send_header(key, value)
        self.end_headers()

    def form_data(self):
        length = min(int(self.headers.get("Content-Length", "0") or "0"), 16000)
        raw = self.rfile.read(length).decode("utf-8", "replace")
        return parse_qs(raw, keep_blank_values=True)

    def current_user(self):
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
            morsel = jar.get("sid")
            token = morsel.value if morsel else ""
            return SESSIONS.get(token)
        except Exception:
            return None

    def do_GET(self):
        parsed = urlparse(self.path)
        q = parse_qs(parsed.query, keep_blank_values=True)
        path = parsed.path

        if path == "/":
            user = self.current_user()
            auth = ('<a href="/dashboard">Dashboard</a><a href="/logout">Logout (' +
                    html.escape(user["username"]) + ')</a>') if user else '<a href="/login">Login</a><a href="/register">Register</a>'
            body = ('<div class="top"><div><small>PERSONAL WEB SECURITY RANGE</small>'
                    '<h1>KALI TEST HAMLE PRO</h1><p>A full website-style target hosted on your Windows 10 machine and tested from Kali.</p></div>'
                    '<span class="tag">PRIVATE LAB ONLY</span></div>'
                    '<div class="notice"><b>Lab boundary:</b> synthetic accounts and records only. Run on VMware Host-only (VMnet1), never publish this vulnerable app or expose it to the public internet.</div>'
                    '<nav><a href="/">Home</a><a href="/products">Products</a><a href="/search">Search</a>'
                    '<a href="/comments">Community</a><a href="/profile?id=2">Profile demo</a>' + auth + '</nav>'
                    '<h2>Training modules</h2><div class="grid">' +
                    card("01 · Authentication", "Registration, login, logout, session cookies and role-based pages.", "/login") +
                    card("02 · Member dashboard", "A logged-in user area with a simulated account page.", "/dashboard") +
                    card("03 · Admin console", "A role-restricted admin area containing fictional lab-only data.", "/admin") +
                    card("04 · Product search", "A local SQLite-backed search feature.", "/search") +
                    card("05 · Community comments", "A message board with synthetic records.", "/comments") +
                    card("06 · Notes API", "A JSON endpoint for access-control testing.", "/api/notes?id=1") +
                    card("07 · Message preview", "A reflected input preview page.", "/echo") +
                    card("08 · DOM playground", "A browser-side rendering exercise.", "/dom") +
                    '</div><h2>Demo accounts</h2><div class="panel"><p><b>Admin:</b> admin / lab-admin-pass-123</p>'
                    '<p><b>Member:</b> sara / sara-demo-pass</p><p><b>Guest:</b> guest / guest-demo-pass</p>'
                    '<small>These credentials are fictional and exist only in this lab database.</small></div>')
            return self.send_body(page("Home", body))

        if path == "/health":
            return self.send_body(json.dumps({"app":"Kali Test Hamle Pro","status":"up","mode":"training"}, indent=2),
                                  content_type="application/json; charset=utf-8")

        if path == "/robots.txt":
            return self.send_body("User-agent: *\nDisallow: /admin\nDisallow: /api/\n",
                                  content_type="text/plain; charset=utf-8")

        if path == "/login":
            body = ('<a href="/">← Home</a><h1>Member login</h1><p>Sign in to your training account.</p>'
                    '<form method="post" action="/login"><label>Username</label><input name="username" autocomplete="off" required>'
                    '<label>Password</label><input name="password" type="password" required>'
                    '<button class="primary">Sign in</button></form><p>No account? <a href="/register">Register here</a>.</p>')
            return self.send_page("Login", body)

        if path == "/register":
            body = ('<a href="/">← Home</a><h1>Create account</h1><form method="post" action="/register">'
                    '<label>Username</label><input name="username" minlength="3" maxlength="32" required>'
                    '<label>Email</label><input name="email" type="email" required>'
                    '<label>Password</label><input name="password" type="password" minlength="4" required>'
                    '<button class="primary">Create lab account</button></form>')
            return self.send_page("Register", body)

        if path == "/logout":
            jar = SimpleCookie()
            try:
                jar.load(self.headers.get("Cookie", ""))
                morsel = jar.get("sid")
                if morsel:
                    SESSIONS.pop(morsel.value, None)
            except Exception:
                pass
            return self.redirect("/", [("Set-Cookie", "sid=; Path=/; Max-Age=0")])

        if path == "/dashboard":
            user = self.current_user()
            if not user:
                return self.redirect("/login")
            body = ('<a href="/">← Home</a><h1>Member dashboard</h1><div class="panel">'
                    '<p>Signed in as <b>' + html.escape(user["username"]) + '</b></p>'
                    '<p>Role: <b>' + html.escape(user["role"]) + '</b></p>'
                    '<p>Email: <b>' + html.escape(user.get("email", "")) + '</b></p></div>'
                    '<h2>Account actions</h2><form method="post" action="/account/email">'
                    '<label>Change email (CSRF training route)</label><input name="email" type="email" required>'
                    '<button>Update email</button></form><p><a href="/profile?id=' + str(user["id"]) +
                    '">View profile</a> · <a href="/logout">Logout</a></p>')
            return self.send_page("Dashboard", body)

        if path == "/admin":
            user = self.current_user()
            if not user:
                return self.redirect("/login")
            if user["role"] != "admin":
                return self.send_page("Forbidden", '<h1>403 · Admin role required</h1><p><a href="/dashboard">Back to dashboard</a></p>', 403)
            body = ('<a href="/dashboard">← Dashboard</a><h1>Admin console</h1>'
                    '<div class="notice">Training-only admin area. All records and flags are synthetic.</div>'
                    '<div class="panel"><h2>Admin lab record</h2><p>FLAG{admin_console_access}</p>'
                    '<p>Demo user count: 3</p><p>Environment: isolated training application</p></div>')
            return self.send_page("Admin console", body)

        if path == "/products":
            with db_connect() as db:
                rows = db.execute("SELECT id,name,description,price FROM products ORDER BY id").fetchall()
            rendered = "".join('<div class="result"><b>' + html.escape(row["name"]) + '</b><p>' +
                               html.escape(row["description"]) + '</p><small>USD ' + format(row["price"], ".2f") +
                               '</small></div>' for row in rows)
            return self.send_page("Products", '<a href="/">← Home</a><h1>Product catalogue</h1>' + rendered)

        if path == "/search":
            term = q.get("q", [""])[0]
            # INTENTIONALLY VULNERABLE: query concatenates the submitted search term.
            sql = "SELECT id,name,description,price FROM products WHERE name LIKE '%" + term + "%'"
            try:
                with db_connect() as db:
                    rows = db.execute(sql).fetchall()
                rendered = "".join('<div class="result"><b>' + html.escape(row["name"]) + '</b> — ' +
                                   html.escape(row["description"]) + ' <small>USD ' +
                                   format(row["price"], ".2f") + '</small></div>' for row in rows)
                if not rendered:
                    rendered = "<p>No products found.</p>"
                body = ('<a href="/">← Home</a><h1>Product search</h1><form method="get">'
                        '<label>Search term</label><input name="q" value="' + html.escape(term, quote=True) +
                        '"><button>Search</button></form>' + rendered)
                return self.send_page("Search", body)
            except sqlite3.Error as exc:
                return self.send_page("Database response", '<a href="/">← Home</a><h1>Database response</h1><pre>' +
                                      html.escape(str(exc)) + '</pre>', 400)

        if path == "/echo":
            message = q.get("message", [""])[0]
            # INTENTIONALLY VULNERABLE: raw reflected content is inserted as HTML.
            body = ('<a href="/">← Home</a><h1>Message preview</h1><form method="get">'
                    '<label>Preview text</label><input name="message" value="' + html.escape(message, quote=True) +
                    '"><button>Preview</button></form><div class="result"><b>Preview:</b><div>' +
                    message + '</div></div>')
            return self.send_page("Message preview", body)

        if path == "/dom":
            body = """<a href="/">← Home</a><h1>DOM playground</h1>
<p>This route reads the browser URL fragment and renders it into the preview.</p>
<div class="result" id="preview">Nothing in the fragment yet.</div>
<script>
const fragment = decodeURIComponent(location.hash.slice(1));
if (fragment) {
  // INTENTIONALLY VULNERABLE: fragment is interpreted as HTML.
  document.getElementById('preview').innerHTML = fragment;
}
</script>"""
            return self.send_page("DOM playground", body)

        if path == "/comments":
            with db_connect() as db:
                rows = db.execute("SELECT username,body,created_at FROM comments ORDER BY id DESC").fetchall()
            # INTENTIONALLY VULNERABLE: stored comment body is rendered without output encoding.
            rendered = "".join('<div class="result"><b>' + html.escape(row["username"]) +
                               '</b><small> · ' + html.escape(row["created_at"]) +
                               '</small><div>' + row["body"] + '</div></div>' for row in rows)
            user = self.current_user()
            name_value = html.escape(user["username"], quote=True) if user else "Guest"
            body = ('<a href="/">← Home</a><h1>Community board</h1>'
                    '<form method="post" action="/comments"><label>Display name</label><input name="username" value="' +
                    name_value + '"><label>Message</label><textarea name="body" rows="3" required></textarea>'
                    '<button class="primary">Post message</button></form>' + rendered)
            return self.send_page("Community board", body)

        if path == "/profile":
            ident = q.get("id", ["1"])[0]
            # INTENTIONALLY VULNERABLE: no caller or ownership check.
            with db_connect() as db:
                row = db.execute("SELECT id,username,role,email FROM users WHERE id=?", (ident,)).fetchone()
            if not row:
                return self.send_page("Profile", '<a href="/">← Home</a><h1>Profile not found</h1>', 404)
            body = ('<a href="/">← Home</a><h1>User profile</h1><div class="result"><p>ID: <b>' +
                    str(row["id"]) + '</b></p><p>Username: <b>' + html.escape(row["username"]) +
                    '</b></p><p>Role: <b>' + html.escape(row["role"]) + '</b></p><p>Email: <b>' +
                    html.escape(row["email"] or "") + '</b></p></div>')
            return self.send_page("User profile", body)

        if path == "/api/notes":
            ident = q.get("id", ["1"])[0]
            # INTENTIONALLY VULNERABLE: note is returned without authorization.
            with db_connect() as db:
                row = db.execute("SELECT id,owner_id,title,body FROM notes WHERE id=?", (ident,)).fetchone()
            if not row:
                return self.send_body(json.dumps({"error":"note not found"}), 404, "application/json; charset=utf-8")
            return self.send_body(json.dumps(dict(row), ensure_ascii=False, indent=2),
                                  content_type="application/json; charset=utf-8")

        return self.send_page("Not found", '<a href="/">← Home</a><h1>404 · Route not found</h1>', 404)

    def do_POST(self):
        path = urlparse(self.path).path
        form = self.form_data()

        if path == "/register":
            username = form.get("username", [""])[0].strip()
            email = form.get("email", [""])[0].strip()
            password = form.get("password", [""])[0]
            if len(username) < 3 or len(username) > 32 or len(password) < 4:
                return self.send_page("Registration error", '<h1>Invalid registration details</h1>', 400)
            try:
                with db_connect() as db:
                    db.execute("INSERT INTO users(username,password,role,email) VALUES(?,?,?,?)",
                               (username, password, "user", email))
                return self.redirect("/login")
            except sqlite3.IntegrityError:
                return self.send_page("Registration error", '<h1>Username already exists</h1><p><a href="/register">Try again</a></p>', 409)

        if path == "/login":
            username = form.get("username", [""])[0]
            password = form.get("password", [""])[0]
            # INTENTIONALLY VULNERABLE: credentials are interpolated into SQL.
            sql = "SELECT id,username,role,email FROM users WHERE username='" + username + "' AND password='" + password + "'"
            try:
                with db_connect() as db:
                    row = db.execute(sql).fetchone()
                if not row:
                    return self.send_page("Login rejected", '<a href="/">← Home</a><h1>Login rejected</h1><p>Credentials not accepted.</p>', 401)
                token = secrets.token_hex(12)
                user = {"id": row["id"], "username": row["username"], "role": row["role"], "email": row["email"] or ""}
                SESSIONS[token] = user
                # INTENTIONALLY WEAK COOKIE: missing HttpOnly, SameSite and Secure attributes.
                cookie = "sid=" + token + "; Path=/"
                body = ('<a href="/">← Home</a><h1 class="good">Login accepted</h1><div class="panel">'
                        '<p>Welcome, <b>' + html.escape(user["username"]) + '</b>.</p><p>Role: <b>' +
                        html.escape(user["role"]) + '</b>.</p><p><a class="btn primary" href="/dashboard">Open dashboard</a></p>'
                        '<small>Training login creates an in-memory lab session. No real account or external service is involved.</small></div>')
                return self.send_page("Login result", body, extra_headers=[("Set-Cookie", cookie)])
            except sqlite3.Error as exc:
                return self.send_page("Database response", '<h1>Database response</h1><pre>' +
                                      html.escape(str(exc)) + '</pre>', 400)

        if path == "/comments":
            username = form.get("username", ["Guest"])[0][:40]
            body_text = form.get("body", [""])[0][:1000]
            if not body_text.strip():
                return self.send_page("Comment error", '<h1>Message cannot be empty</h1>', 400)
            with db_connect() as db:
                db.execute("INSERT INTO comments(username,body) VALUES(?,?)", (username, body_text))
            return self.redirect("/comments")

        if path == "/account/email":
            user = self.current_user()
            if not user:
                return self.redirect("/login")
            new_email = form.get("email", [""])[0][:120]
            # INTENTIONALLY VULNERABLE: no CSRF token/origin check on this state change.
            with db_connect() as db:
                db.execute("UPDATE users SET email=? WHERE id=?", (new_email, user["id"]))
            user["email"] = new_email
            return self.redirect("/dashboard")

        return self.send_page("Not found", '<h1>404 · Route not found</h1>', 404)

    def do_OPTIONS(self):
        self.send_body("", 204)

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
    print("KALI TEST HAMLE PRO — PRIVATE TRAINING TARGET")
    print("Open: http://" + HOST + ":" + str(PORT))
    print("Use loopback or VMware VMnet1 Host-only only. Stop with Ctrl+C.")
    print("=" * 60)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping lab...")
    finally:
        server.server_close()

if __name__ == "__main__":
    main()
