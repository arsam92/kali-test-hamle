#!/usr/bin/env python3
"""Kali Test Hamle: deliberately vulnerable LOCAL-ONLY web-security lab."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
from pathlib import Path
import os
import ipaddress
import html
import json
import sqlite3

HOST = os.environ.get("LAB_HOST", "127.0.0.1").strip()
PORT = int(os.environ.get("LAB_PORT", "5000"))
DB_PATH = Path(__file__).with_name("lab.db")

def db_connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db

def init_db():
    with db_connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT, password TEXT, role TEXT);
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT, description TEXT, price REAL);
        CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, owner_id INTEGER, title TEXT, body TEXT);
        """)
        if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            db.executemany("INSERT INTO users VALUES(?,?,?,?)", [
                (1, "admin", "lab-admin-pass-123", "admin"),
                (2, "sara", "sara-demo-pass", "user"),
                (3, "guest", "guest-demo-pass", "user")])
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

STYLE = """
<style>
:root{color-scheme:dark;--bg:#090d18;--panel:#121a2b;--line:#263550;--cyan:#62e6ef;--muted:#a8b5c9}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 15% 0%,#172746 0,transparent 36%),var(--bg);color:#edf4ff;font:16px/1.6 system-ui,Segoe UI,sans-serif}
main{width:min(1050px,92vw);margin:38px auto 70px}.top{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
h1{font-size:clamp(2rem,5vw,3.2rem);line-height:1.1;margin:16px 0;color:var(--cyan)}h2{margin-top:0}
p{color:var(--muted)}a{color:var(--cyan)}.pill{border:1px solid #8e3b63;color:#ffafd2;border-radius:20px;padding:5px 12px;font-size:.8rem}
.notice{padding:14px 18px;border:1px solid #9a6c2c;background:#3a2a12;border-radius:12px;color:#ffe1a3;margin:20px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(245px,1fr));gap:15px;margin-top:22px}
.card{background:linear-gradient(145deg,#17233a,#101827);border:1px solid var(--line);border-radius:16px;padding:19px;box-shadow:0 12px 30px #0003}
.card h3{margin:0 0 8px;color:#fff}.card p{min-height:50px}.card a,.btn{display:inline-block;background:#163748;border:1px solid #286577;border-radius:9px;padding:8px 13px;text-decoration:none}
label{display:block;margin:12px 0 5px;color:#c7d4e8}input,textarea{width:100%;padding:11px;border:1px solid #415473;background:#080f1c;color:white;border-radius:8px;font:inherit}
button{margin-top:14px;padding:10px 16px;border:0;border-radius:9px;background:var(--cyan);color:#07131a;font-weight:700;cursor:pointer}
pre,code{background:#080f1c;border:1px solid #253651;border-radius:8px;padding:3px 6px;overflow-wrap:anywhere}pre{padding:15px;overflow:auto}
.result{border:1px solid var(--line);border-radius:12px;padding:16px;margin:18px 0;background:#0d1524}
small{color:#93a5bd}.back{display:inline-block;margin-bottom:16px}.footer{margin-top:35px;border-top:1px solid var(--line);padding-top:18px;color:#8192aa;font-size:.9rem}
</style>
"""

def page(title, body):
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · Kali Test Hamle</title>{STYLE}</head><body><main>{body}<div class="footer">Kali Test Hamle · local training lab · 127.0.0.1 only</div></main></body></html>'

def card(title, description, href, label="Open challenge"):
    return f'<article class="card"><h3>{title}</h3><p>{description}</p><a href="{href}">{label} →</a></article>'

HOME = page("Home", """
<div class="top"><div><small>PERSONAL CYBERSECURITY TRAINING RANGE</small><h1>KALI TEST HAMLE</h1>
<p>Practice web-security tools against a deliberately vulnerable app running on your own Kali VM.</p></div><span class="pill">LOCAL ONLY · PORT 5000</span></div>
<div class="notice"><b>Safety boundary:</b> This app listens only on 127.0.0.1. Keep it local. Do not bind it to 0.0.0.0, deploy it to GitHub Pages, or expose it through port forwarding.</div>
<h2>Challenge board</h2><p>Choose a feature, inspect its requests, and document what you observe. The weaknesses are intentional.</p>
<div class="grid">
""" + card("01 · Product search", "A local SQLite catalogue. Topic: SQL injection.", "/search") +
card("02 · Login lab", "An intentionally unsafe authentication query.", "/login") +
card("03 · Message preview", "A message is reflected in the response. Topic: reflected XSS.", "/echo") +
card("04 · DOM playground", "The page reads the URL fragment. Topic: DOM-based XSS.", "/dom") +
card("05 · User profiles", "Profiles are addressed by numeric identifiers. Topic: access control.", "/profile?id=1") +
card("06 · Notes API", "A JSON endpoint returns notes by identifier. Topic: IDOR.", "/api/notes?id=1", "View JSON endpoint") +
"""</div>
<h2 style="margin-top:30px">Routes</h2><pre>GET  /search?q=...
POST /login
GET  /echo?message=...
GET  /dom#...
GET  /profile?id=...
GET  /api/notes?id=...</pre>
<p><small>All accounts and records are fictional and stored in a local SQLite database beside app.py.</small></p>
""")

class LabHandler(BaseHTTPRequestHandler):
    server_version = "KTH-Lab/1.0"

    def log_message(self, fmt, *args):
        print("[lab] " + (fmt % args))

    def send_body(self, body, status=200, content_type="text/html; charset=utf-8"):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_page(self, title, body, status=200):
        self.send_body(page(title, body), status)

    def read_form(self):
        length = min(int(self.headers.get("Content-Length", "0") or "0"), 10000)
        raw = self.rfile.read(length).decode("utf-8", "replace")
        return parse_qs(raw, keep_blank_values=True)

    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query, keep_blank_values=True)
        path = parsed.path

        if path == "/":
            return self.send_body(HOME)

        if path == "/search":
            term = params.get("q", [""])[0]
            # INTENTIONALLY VULNERABLE: input is concatenated into SQL.
            query = "SELECT id,name,description,price FROM products WHERE name LIKE '%" + term + "%'"
            try:
                with db_connect() as db:
                    rows = db.execute(query).fetchall()
                rendered = "".join(
                    "<div class='result'><b>" + html.escape(row["name"]) + "</b> — " +
                    html.escape(row["description"]) + " <small>USD " +
                    format(row["price"], ".2f") + "</small></div>" for row in rows)
                if not rendered:
                    rendered = "<p>No products found.</p>"
                body = '<a class="back" href="/">← Lab home</a><h1>Product search</h1><p>Search the local product catalogue.</p>' + \
                    '<form method="get"><label>Search term</label><input name="q" value="' + html.escape(term, quote=True) + \
                    '"><button>Search</button></form>' + rendered
                return self.send_page("Product search", body)
            except sqlite3.Error as exc:
                return self.send_page("Database response", '<a href="/">← Lab home</a><h1>Database response</h1><pre>' +
                                      html.escape(str(exc)) + '</pre>', 400)

        if path == "/login":
            body = """<a class="back" href="/">← Lab home</a><h1>Login lab</h1>
<p>Test how authentication queries should be constructed safely.</p>
<form method="post" action="/login"><label>Username</label><input name="username" autocomplete="off">
<label>Password</label><input name="password" type="password"><button>Sign in</button></form>"""
            return self.send_page("Login lab", body)

        if path == "/echo":
            message = params.get("message", [""])[0]
            # INTENTIONALLY VULNERABLE: untrusted input is inserted as raw HTML.
            body = '<a class="back" href="/">← Lab home</a><h1>Message preview</h1><form method="get">' + \
                '<label>Preview message</label><input name="message" value="' + html.escape(message, quote=True) + \
                '"><button>Preview</button></form><div class="result"><b>Preview:</b><div>' + message + '</div></div>'
            return self.send_page("Message preview", body)

        if path == "/dom":
            body = """<a class="back" href="/">← Lab home</a><h1>DOM playground</h1>
<p>This page reads the URL fragment and places it into the preview area.</p>
<div class="result" id="preview">Nothing in the fragment yet.</div>
<p><small>Training topic: DOM sinks and safe text rendering.</small></p>
<script>
const fragment = decodeURIComponent(location.hash.slice(1));
if (fragment) {
  // INTENTIONALLY VULNERABLE: untrusted fragment is interpreted as HTML.
  document.getElementById('preview').innerHTML = fragment;
}
</script>"""
            return self.send_page("DOM playground", body)

        if path == "/profile":
            ident = params.get("id", ["1"])[0]
            with db_connect() as db:
                # INTENTIONALLY VULNERABLE: no caller identity/ownership check.
                row = db.execute("SELECT id,username,role FROM users WHERE id=?", (ident,)).fetchone()
            if not row:
                return self.send_page("Profile", '<a href="/">← Lab home</a><h1>Profile not found</h1>', 404)
            body = '<a class="back" href="/">← Lab home</a><h1>User profile</h1><div class="result">' + \
                '<p>User ID: <b>' + str(row["id"]) + '</b></p><p>Username: <b>' + html.escape(row["username"]) + \
                '</b></p><p>Role: <b>' + html.escape(row["role"]) + '</b></p></div>'
            return self.send_page("User profile", body)

        if path == "/api/notes":
            ident = params.get("id", ["1"])[0]
            with db_connect() as db:
                # INTENTIONALLY VULNERABLE: no authorization check before returning the note.
                row = db.execute("SELECT id,owner_id,title,body FROM notes WHERE id=?", (ident,)).fetchone()
            if not row:
                return self.send_body(json.dumps({"error": "note not found"}), 404, "application/json; charset=utf-8")
            return self.send_body(json.dumps(dict(row), ensure_ascii=False, indent=2),
                                  content_type="application/json; charset=utf-8")

        return self.send_page("Not found", '<a href="/">← Lab home</a><h1>404 · Route not found</h1>', 404)

    def do_POST(self):
        if urlparse(self.path).path != "/login":
            return self.send_page("Not found", '<a href="/">← Lab home</a><h1>404 · Route not found</h1>', 404)
        form = self.read_form()
        username = form.get("username", [""])[0]
        password = form.get("password", [""])[0]
        # INTENTIONALLY VULNERABLE: form values are interpolated into SQL.
        query = "SELECT id,username,role FROM users WHERE username='" + username + "' AND password='" + password + "'"
        try:
            with db_connect() as db:
                row = db.execute(query).fetchone()
            if row:
                body = '<a class="back" href="/">← Lab home</a><h1>Login accepted</h1><div class="result">Welcome, <b>' + \
                    html.escape(row["username"]) + '</b>. Role: <b>' + html.escape(row["role"]) + \
                    '</b>.</div><p><small>Training response only; no real session is created.</small></p>'
                return self.send_page("Login result", body)
            return self.send_page("Login result", '<a href="/">← Lab home</a><h1>Login rejected</h1>', 401)
        except sqlite3.Error as exc:
            return self.send_page("Database response", '<a href="/">← Lab home</a><h1>Database response</h1><pre>' +
                                  html.escape(str(exc)) + '</pre>', 400)

def main():
    # Bind only to an explicitly selected local/private interface.
    # Default remains loopback; wildcard/public binds are rejected.
    try:
        bind_ip = ipaddress.ip_address(HOST)
    except ValueError:
        raise SystemExit("LAB_HOST must be an IP address assigned to this machine.")
    if bind_ip.is_unspecified or bind_ip.is_multicast or bind_ip.is_link_local:
        raise SystemExit("Refusing wildcard, multicast, or link-local bind addresses.")
    if not (bind_ip.is_loopback or bind_ip.is_private):
        raise SystemExit("Refusing non-private bind address. Use loopback or a private lab interface.")
    if not (1 <= PORT <= 65535):
        raise SystemExit("LAB_PORT must be between 1 and 65535.")
    init_db()
    server = HTTPServer((HOST, PORT), LabHandler)
    print("=" * 56)
    print("KALI TEST HAMLE — LOCAL TRAINING LAB")
    print(f"Open: http://{HOST}:{PORT}")
    print("Private/loopback interface only. Stop with Ctrl+C.")
    print("=" * 56)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping lab...")
    finally:
        server.server_close()

if __name__ == "__main__":
    main()
