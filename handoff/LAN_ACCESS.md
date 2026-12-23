# JalRakshak on a Windows Wi-Fi network

Historical LAN verification notes. Use the [authenticated public HTTPS guide](PUBLIC_HTTPS.md) for the current deployment.

Run the dashboard and inference API from the same Uvicorn process on **TCP 8000**. Antigravity's health, data, manual inference and CSV upload requests are relative to the dashboard origin. No frontend dev server or CORS configuration is needed for this setup.

## Startup

Use a trusted Wi-Fi network or hotspot in the Windows **Private** profile. On the server PC confirm the active profile and find the IPv4 address of the interface connected to the same network as the other devices.

```powershell
netsh advfirewall show currentprofile
ipconfig
```

The Wi-Fi address observed during validation was **10.60.218.182**. The commands used to bind and test that interface are below. Replace the address if you switch networks, enable a hotspot, or receive a different DHCP address. Use the hotspot-facing interface IPv4 if this PC hosts the hotspot.

```powershell
Set-Location -LiteralPath 'C:\Users\Amogh B V\Documents\Hackathon\Muse'
$JalLanIp = '10.60.218.182'
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'
python -m uvicorn jalrakshak.member4_api:app --host $JalLanIp --port 8000 --workers 1 --no-proxy-headers
```

Open **http://10.60.218.182:8000/** from the host or from other devices on the same Wi-Fi, with the current address substituted as needed. An explicit IPv4 bind avoids listening on unrelated adapters. The single server process loads four artifacts during its lifespan startup. It reuses those pipelines for simultaneous requests.

## Firewall

Keep Windows Firewall enabled. The network observed during the host-side test was **Public** with an inbound block policy. No firewall rules or network categories were changed. For peer testing use a trusted Private Wi-Fi or hotspot where devices can communicate. Leave a managed, campus, guest, or otherwise untrusted network in its assigned profile.

If peers on the trusted Private network are blocked and a suitable allow rule does not already exist, use **administrator PowerShell** to add one inbound TCP rule. Set the address and interface alias to match the server binding. Scope `-RemoteAddress` to the testers' IPv4 addresses when known, or use `LocalSubnet4` on a trusted demo subnet.

```powershell
$JalLanIp = '10.60.218.182'
$JalLanInterface = 'Wi-Fi'
$JalPython = (python -c 'import sys; print(sys.executable)').Trim()
New-NetFirewallRule -Name 'JalRakshak-Private-TCP8000' -DisplayName 'JalRakshak Private TCP 8000' `
  -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8000 -Profile Private `
  -LocalAddress $JalLanIp -InterfaceAlias $JalLanInterface -RemoteAddress LocalSubnet4 `
  -Program $JalPython -EdgeTraversalPolicy Block
```

Refresh the rule's address and alias when the interface changes. A Public exception or router port forward is unnecessary. If a phone cannot open the server's `/health` URL on the Private network, verify that both devices are on the same network, the rule matches the active interface, and the access point permits peer traffic. [Microsoft firewall rule reference](https://learn.microsoft.com/powershell/module/netsecurity/new-netfirewallrule) · [Uvicorn binding settings](https://www.uvicorn.org/settings/#socket-binding)

## Demo verification

1. Open the LAN URL on each device and check that all four components report ready.
2. In Sample analysis, manually enter measurements from one row of [the held-out demo CSV](../evaluation/demo_samples.csv), then submit. WQ-0047 is a classifier-only flag and WQ-0113 is an anomaly-only flag.
3. In Batch screening, upload the same file. Expect two live responses and zero validation errors. Devices can submit at the same time.

The host reached the actual Wi-Fi-bound socket. Desktop and mobile-sized Edge browser sessions used manual entry and uploaded the demo CSV concurrently. Both flows displayed live results and returned matching evidence for the shared sample. The dashboard, API, and Analyst used the same LAN origin. A separate HTTP check sent 16 simultaneous requests and all returned complete results. The lifecycle test checks eight overlapping requests, one artifact-load call, identical fitted model objects before and after, and zero calls to fit. A second physical device was not available. The active Public profile prevents treating the host-side test as proof of peer connectivity.
