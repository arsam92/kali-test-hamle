# Kali Test Hamle Pro — Single-Finding Challenge

A full website-style target running on Windows 10, assessed from Kali Linux over a VMware Host-only network.

## Lab design

This version keeps the normal site features (registration, login, sessions, dashboard, administrator panel, catalogue, search and community) and is intended to have **one deliberately planted application-level weakness**. Other application controls are hardened for the exercise.

The planted issue is an authorization/ownership logic error in one authenticated API resource. Its route is not linked in the visible site navigation. Finding it is the challenge.

## Safety and scope

- Use VMware Host-only / VMnet1, not Bridged mode.
- Do not publish this app with GitHub Pages or host it on a public server.
- Do not configure router port forwarding or bind to 0.0.0.0.
- The Windows launcher binds the app only to the detected private VMnet1 address.
- Add a Windows Firewall rule only for Kali's VMnet1 IP and TCP port 5000.
- All accounts, notes, products and flags are fictional.
- The app is intentionally vulnerable. Do not reuse it in a real project.
- Use active testing only against this private lab host.

## 1. Prepare VMware networking

1. On the Windows 10 host, open VMware Virtual Network Editor.
2. Ensure VMnet1 is configured as Host-only.
3. Keep Kali's existing NAT adapter if it is needed for internet access.
4. In Kali VM Settings, add a second Network Adapter and choose Custom: VMnet1.
5. Do not choose Bridged mode.

## 2. Start the server on Windows 10

Install Python 3 and Git if needed. Open PowerShell:

~~~powershell
git clone https://github.com/arsam92/kali-test-hamle.git
cd kali-test-hamle
powershell -ExecutionPolicy Bypass -File .\run-windows.ps1
~~~

If you already cloned the repo, run git pull inside the existing folder before starting it.

On first launch, the Windows console prints a one-time generated admin password. Save it locally. It is not shown on the public web page. The SQLite database is stored in this folder and is ignored by Git.

If Git is not installed, download the repository ZIP from GitHub, extract it, open PowerShell in that folder, and run the PowerShell launcher.

## 3. Find Kali's VMnet1 address

Start Kali and run:

~~~bash
ip -br -4 addr
~~~

Find the second network adapter assigned to VMnet1. It should have a private IPv4 address in the same subnet as the Windows VMnet1 address. If there is no address, check that VMnet1 DHCP is enabled in VMware Virtual Network Editor.

## 4. Add a narrow Windows Firewall rule

Open PowerShell as Administrator on Windows. Replace both example IPs with the actual VMnet1 addresses:

~~~powershell
New-NetFirewallRule -DisplayName "Kali Test Hamle VMnet1 lab" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 5000 -LocalAddress "WINDOWS_VMNET1_IP" -RemoteAddress "KALI_VMNET1_IP" -Profile Any
~~~

Do not use Any for RemoteAddress. Do not create a broad inbound rule. This allows only the Kali VMnet1 address to reach the lab.

## 5. Verify from Kali

Replace the example address with the Windows VMnet1 address:

~~~bash
curl -i http://WINDOWS_VMNET1_IP:5000/
~~~

The response should show the website home page. Stop the server with Ctrl+C when finished.

## 6. Kali assessment plan

Use only the Windows VMnet1 address as the target. Tools are selected by purpose; Kali contains many tools for unrelated platforms, so using every installed utility would be meaningless and could create unnecessary traffic.

- Network discovery and service identification: Nmap.
- HTTP fingerprinting and response inspection: WhatWeb and curl.
- Web-server configuration review: Nikto.
- Content/path discovery: Gobuster or Feroxbuster with a small wordlist and a low request rate.
- Request/response review: Burp Suite Community or OWASP ZAP.
- Template-based checks: Nuclei using safe, relevant checks only.
- Packet-level observation: Wireshark on the VMnet1 interface.
- SQL injection verification tools are not expected to find SQL injection in this version; search and login use parameterized SQL.
- Metasploit is not an appropriate default for this single web-authorization challenge; do not run unrelated exploit modules.

Start with passive checks, then do controlled validation. Avoid high-rate scans.

## Website features

- Registration with hashed passwords
- Login and logout with expiring in-memory sessions
- CSRF tokens on state-changing forms
- Member dashboard and administrator-only panel
- Product catalogue and parameterized search
- Community posts with output encoding
- Security headers and hardened session cookie attributes
- Synthetic local data only

## Reset

Stop the server and delete lab.db from the repository folder on Windows. Start the server again; it creates a fresh database and generates a new one-time admin password.


## Kali tool-by-tool workflow

See [KALI-PLAYBOOK.md](KALI-PLAYBOOK.md) for a scoped toolchain covering network discovery, web fingerprinting, configuration review, content discovery, proxy analysis and packet inspection.
