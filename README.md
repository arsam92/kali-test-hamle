# Kali Test Hamle — Local Web Security Lab

A deliberately vulnerable web application for practicing security testing in a private lab you control.

## Safety and scope

- Default mode binds to 127.0.0.1:5000.
- The Windows launcher binds only to the IPv4 address of VMware's VMnet1 Host-only adapter.
- Do not deploy this intentionally vulnerable app to GitHub Pages, a public host, or a production server.
- Do not bind it to 0.0.0.0 or ::, do not configure router port-forwarding, and do not bridge the target VM/network to your normal LAN.
- Use only fictional lab data. The local SQLite database (lab.db) is created on first run and is ignored by Git.
- Keep testing limited to this lab and machines you own or have explicit permission to assess.

## Requirements

Python 3. No pip packages, Docker, or database server are required.

## Run locally on Kali

~~~bash
git clone https://github.com/arsam92/kali-test-hamle.git
cd kali-test-hamle
python3 app.py
~~~

Open http://127.0.0.1:5000 inside the same Kali VM.

## Run on a Windows host and test from Kali

This mode is for a private VMware Host-only network, not the public internet.

1. In VMware Virtual Network Editor, make sure VMnet1 is configured as Host-only.
2. In the Kali VM settings, add a second Network Adapter and set it to Custom: VMnet1. Keep the existing NAT adapter if Kali also needs internet access. Do not use Bridged mode for this lab.
3. On Windows, install Git and Python 3 if they are not already installed.
4. Open PowerShell and run:

~~~powershell
git clone https://github.com/arsam92/kali-test-hamle.git
cd kali-test-hamle
.\run-windows.ps1
~~~

If PowerShell blocks the script, run this one command (it applies the bypass only to this launch):

~~~powershell
powershell -ExecutionPolicy Bypass -File .\run-windows.ps1
~~~

The launcher discovers the VMware VMnet1 IPv4 address and sets LAB_HOST to that exact address. The Python app refuses wildcard and non-private bind addresses. Keep the PowerShell window open while testing.

5. Find the Windows VMnet1 address in the launcher's output. In Kali, run ip -br -4 addr and identify the address on the newly added VMnet1 interface.
6. Only after you know Kali's VMnet1 IP, create a Windows Firewall inbound rule for TCP port 5000 that is restricted to:
   - Local address: the Windows VMnet1 IP printed by the launcher.
   - Remote address: the Kali VMnet1 IP.
   - Profile: Private.
7. From Kali, first verify connectivity with ping WINDOWS_VMNET1_IP, then request http://WINDOWS_VMNET1_IP:5000.

Do not create a broad allow-any-remote-address rule. Do not expose port 5000 on Wi-Fi/Ethernet, and do not enable router port-forwarding. When finished, stop the server with Ctrl+C and disable/remove the narrow firewall rule.

## Training targets

| Route | Method | Learning topic |
|---|---|---|
| /search?q=... | GET | SQL injection in a product search |
| /login | GET / POST | SQL injection in an authentication query |
| /echo?message=... | GET | Reflected cross-site scripting |
| /dom#... | GET | DOM-based cross-site scripting |
| /profile?id=... | GET | Broken object-level authorization |
| /api/notes?id=... | GET | IDOR / unauthorized record access |

The weaknesses are intentional. Observe requests and responses with your proxy and scanner, record evidence, then compare the behavior with a secure implementation.

## Reset the local lab data

Stop the server and remove lab.db. Then restart app.py. It will recreate its fictional records.

~~~powershell
Remove-Item .\lab.db -ErrorAction SilentlyContinue
~~~

~~~bash
rm -f lab.db
~~~
