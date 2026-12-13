# Kali assessment playbook — Kali Test Hamle Pro

Use these commands only against the Windows host's private VMware VMnet1 address shown by the Windows launcher. Do not substitute a public address or scan a different machine.

Set the target after obtaining the Windows VMnet1 IP:

~~~bash
export TARGET="WINDOWS_VMNET1_IP"
export BASE="http://$TARGET:5000"
~~~

## 1. Confirm connectivity

~~~bash
ip -br -4 addr
nc -vz -w 2 "$TARGET" 5000
curl -i --max-time 5 "$BASE/health"
~~~

## 2. Network discovery and service identification

~~~bash
nmap -Pn -n -sV -p 5000 --reason "$TARGET"
~~~

Keep this first scan limited to the known lab service. Do not scan the whole home, school, or public network.

## 3. Web fingerprinting and response review

~~~bash
whatweb "$BASE/"
curl -sS -D - -o /dev/null "$BASE/"
~~~

## 4. Web-server configuration review

~~~bash
nikto -host "$BASE" -maxtime 60s
~~~

Nikto may report that HSTS is absent. This target intentionally uses plain HTTP only on a private host-only network, so HSTS is not applicable to this HTTP-only lab endpoint.

## 5. Low-rate content discovery

If the common wordlist is installed:

~~~bash
gobuster dir -u "$BASE/" -w /usr/share/wordlists/dirb/common.txt -t 3 --timeout 5s
~~~

Optional alternative:

~~~bash
feroxbuster -u "$BASE/" -w /usr/share/wordlists/dirb/common.txt -t 3 --rate-limit 3 --depth 2
~~~

Use one content-discovery tool at a time and keep request rates low.

## 6. Proxy-based review

- Start Burp Suite Community or OWASP ZAP.
- Use its browser or configure the browser proxy.
- Browse normal site features: register a regular test account, sign in, view the dashboard, change the test account's email, and browse the catalogue.
- Inspect request methods, parameters, cookies, CSRF tokens, response codes, and authorization behavior.
- Start with passive analysis. Use active tests only on this private training target.

## 7. Template-based checks

If Nuclei is installed, use only low-impact technology and misconfiguration templates:

~~~bash
nuclei -u "$BASE/" -tags tech,misconfig -rl 2 -timeout 5
~~~

Review each result manually. A scanner alert is a hypothesis, not proof.

## 8. Packet-level observation

Open Wireshark, select the VMware VMnet1 interface, and use this display filter:

~~~text
ip.addr == WINDOWS_VMNET1_IP && tcp.port == 5000
~~~

The lab uses synthetic accounts and data. Do not capture unrelated interfaces or traffic.

## 9. Tools that are deliberately not part of this exercise

- SQLMap is not expected to find SQL injection: login and search use parameterized SQL.
- Metasploit is not a suitable default for a single web authorization-logic challenge.
- Wi-Fi auditing, password cracking, reverse engineering and memory-forensics tools do not apply to this HTTP-only target.
- Do not use brute-force or denial-of-service modules. The goal is careful discovery and evidence, not volume.

## Reporting template

For any finding, record:
- Affected route and HTTP method
- Preconditions (for example, authenticated as a normal member)
- Request and response evidence with synthetic data only
- Expected access-control behavior versus observed behavior
- Impact limited to this lab
- A remediation recommendation
- A retest result after the fix
