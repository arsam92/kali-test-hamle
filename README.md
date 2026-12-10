# Kali Test Hamle — Local Web Security Lab

A deliberately vulnerable web application for practicing web-security tools against **your own local Kali VM**.

## Safety and scope

- The server binds to **127.0.0.1:5000 only**. It is not exposed to your LAN or the public internet.
- This repository contains intentionally insecure code for training. Do **not** deploy it to GitHub Pages, a public host, or a production server.
- Do not change the bind address to 0.0.0.0 and do not configure port forwarding.
- The app uses fictional users and data. Its SQLite database (lab.db) is created locally and is not committed.

## Requirements

Python 3. No pip packages, Docker, or database server are required.

## Run on Kali

~~~bash
git clone https://github.com/arsam92/kali-test-hamle.git
cd kali-test-hamle
python3 app.py
~~~

Open this address **inside the Kali VM**:

~~~text
http://127.0.0.1:5000
~~~

Stop the server with Ctrl+C.

## Training targets

| Route | Method | Learning topic |
|---|---|---|
| /search?q=... | GET | SQL injection in a product search |
| /login | GET / POST | SQL injection in an authentication query |
| /echo?message=... | GET | Reflected cross-site scripting |
| /dom#... | GET | DOM-based cross-site scripting |
| /profile?id=... | GET | Broken object-level authorization |
| /api/notes?id=... | GET | IDOR / unauthorized record access |

The weaknesses are intentional and isolated to this local practice application. Start by observing requests in your browser's developer tools or an intercepting proxy, then compare what the app does with how a secure implementation should behave.

## Reset the local lab data

Stop the server, remove the local database, and start the app again:

~~~bash
rm -f lab.db
python3 app.py
~~~

The database will be recreated with the original fictional records.
