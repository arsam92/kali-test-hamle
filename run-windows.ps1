$ErrorActionPreference = "Stop"

# Find VMware's Host-only adapter; never select Wi-Fi or Ethernet.
$adapter = Get-NetAdapter -Name "*VMnet1*" -ErrorAction SilentlyContinue |
    Where-Object { $_.Status -eq "Up" } |
    Select-Object -First 1

if (-not $adapter) {
    Write-Host "VMware VMnet1 adapter was not found or is disabled." -ForegroundColor Red
    Write-Host "In VMware Virtual Network Editor, enable VMnet1 as Host-only, then retry."
    exit 1
}

$address = Get-NetIPAddress -InterfaceIndex $adapter.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -ne "127.0.0.1" -and $_.IPAddress -notlike "169.254.*" } |
    Select-Object -First 1

if (-not $address) {
    Write-Host "No usable IPv4 address found on VMnet1." -ForegroundColor Red
    exit 1
}

$env:LAB_HOST = $address.IPAddress
$env:LAB_PORT = "5000"

Write-Host ""
Write-Host "Kali Test Hamle — Windows target server" -ForegroundColor Cyan
Write-Host "Binding only to VMware Host-only adapter: $($env:LAB_HOST):$($env:LAB_PORT)" -ForegroundColor Green
Write-Host "Do not add router port-forwarding or expose this lab to public networks."
Write-Host "Keep this PowerShell window open; Ctrl+C stops the server."
Write-Host ""

if (Get-Command py -ErrorAction SilentlyContinue) {
    py -3 .\app.py
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    python .\app.py
} else {
    Write-Host "Python 3 was not found. Install Python 3 and enable the Python Launcher." -ForegroundColor Red
    exit 1
}
