# Kali Test Hamle Pro — Windows 10 target, Kali tester

This intentionally vulnerable website runs on Windows 10. Kali Linux (inside VMware) is the tester.

## Safety and scope

- Use VMware Host-only / VMnet1, not Bridged mode.
- Do not publish this app with GitHub Pages or host it on a public server.
- Do not configure router port forwarding or bind to 0.0.0.0.
- The Windows launcher binds the app only to the detected private VMnet1 address.
- Add a Windows Firewall rule only for Kali's VMnet1 IP and TCP port 5000.
- All accounts, notes, products and flags are fictional.
- The app intentionally contains SQL injection, XSS and access-control weaknesses. Do not reuse this code in a real project.

## Target features

- Login, registration, logout and in-memory sessions
- Member dashboard and simulated admin console
- SQL injection in product search and login
- Reflected, stored and DOM-based XSS practice routes
- IDOR-style profile and notes endpoints
- A state-changing account route without CSRF protection
- Deliberately incomplete security headers and cookie flags for defensive review

Demo accounts:
- Admin: admin / lab-admin-pass-123
- Member: sara / sara-demo-pass
- Guest: guest / guest-demo-pass

## 1. Prepare VMware networking

1. On the Windows 10 host, open VMware Virtual Network Editor.
2. Ensure VMnet1 is configured as Host-only.
3. Keep Kali's existing NAT adapter if it is needed for internet access.
4. In Kali VM Settings, add a second Network Adapter and choose Custom: VMnet1.
5. Do not choose Bridged mode. The vulnerable target should not be reachable from your normal LAN or the internet.

## 2. Start the server on Windows 10

Install Python 3 for Windows and Git if needed. Open PowerShell:

~~~powershell
git clone https://github.com/arsam92/kali-test-hamle.git
cd kali-test-hamle
powershell -ExecutionPolicy Bypass -File .\run-windows.ps1
~~~

If the repository was already cloned, run git pull inside its folder before starting it.

The launcher prints the Windows VMnet1 IPv4 address, for example 192.168.255.1:5000. Keep the PowerShell window open.

If Git is not installed, download the repository ZIP from GitHub, extract it, open PowerShell in that folder, and run the PowerShell command above.

## 3. Find Kali's VMnet1 address

Start Kali and run:

~~~bash
ip -br -4 addr
~~~

Find the second network adapter added for VMnet1. It should have a private IPv4 address on the same subnet as the Windows VMnet1 address. If it has no IPv4 address, check that VMware's VMnet1 DHCP service is enabled in Virtual Network Editor.

## 4. Add a narrow Windows Firewall rule

Open PowerShell as Administrator on Windows. Replace both example IPs with the actual addresses from steps 2 and 3:

~~~powershell
New-NetFirewallRule -DisplayName "Kali Test Hamle VMnet1 lab" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 5000 -LocalAddress "WINDOWS_VMNET1_IP" -RemoteAddress "KALI_VMNET1_IP" -Profile Private
~~~

Do not use Any for RemoteAddress. Do not make a broad inbound rule. This rule allows only the Kali VMnet1 address to reach the lab service.

## 5. Verify the connection

From Kali, replace the example address with the Windows VMnet1 IP:

~~~bash
curl -i http://WINDOWS_VMNET1_IP:5000/
~~~

The response should contain the Kali Test Hamle Pro home page. The home page also lists the fictional training accounts.

Stop the Windows server with Ctrl+C when finished.

## Kali testing workflow

Use tools only against the Windows VMnet1 address for this lab. Choose tools appropriate to each phase rather than running every Kali tool indiscriminately:

1. Discovery: Nmap, limited to the lab host and its known service port.
2. Fingerprinting: WhatWeb and HTTP header inspection.
3. Web review: Nikto, Gobuster or feroxbuster with a small wordlist and conservative request rate.
4. Proxy analysis: Burp Suite Community or OWASP ZAP.
5. Traffic analysis: Wireshark on the VMnet1 interface.
6. Validation: document evidence, impact and remediation, then repeat the same test to confirm the fix.

Start with passive or low-impact checks. Active testing remains limited to this private VMnet1 target.

## Routes

| Route | Feature |
|---|---|
| /login | Login form, SQL injection and session cookie review |
| /register | Account registration |
| /logout | Session termination |
| /dashboard | Authenticated member dashboard |
| /admin | Role-restricted simulated admin console |
| /search?q=... | SQL injection in product search |
| /echo?message=... | Reflected XSS |
| /comments | Stored XSS |
| /dom#... | DOM-based XSS |
| /profile?id=... | Broken object-level authorization |
| /api/notes?id=... | IDOR-style API access |
| /account/email | CSRF review on state-changing request |
| /robots.txt | Discovery exercise |
| /health | JSON health endpoint |

## Reset the local data

Stop the server, delete lab.db from the repository folder on Windows, then start the server again. It recreates the fictional demo records.
