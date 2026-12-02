"""Add the three Windows network labs as challenges. Safe to run more than once: a challenge whose
title already exists is skipped. After that, instructors edit them from the website like any challenge.

    cd backend && .venv/bin/python -m scripts.add_network_labs
"""
from sqlalchemy import select

from app.core.db import Base, SessionLocal, engine
from app.core import models  # noqa: F401  (register tables)
from app.core.models import Challenge, Writeup
from app.core.security import hash_password
from app.modules.challenges import models as challenge_models  # noqa: F401

SCREENSHOTS = (
    "\n\nSubmitting:\n"
    "• Submit the flag in Submit Flag.\n"
    "• Upload screenshots of your command outputs in Submit Screenshot. Your instructor reviews them, "
    "so tasks that do not end in a flag still count."
)

LABS = [
    {
        "title": "Windows CMD Network Recon",
        "category": "Network",
        "difficulty": "Easy",
        "points": 100,
        "flag": "NEXIS{ttl_128_windows}",
        "description": (
            "Gather network information and troubleshoot connectivity using only Windows CMD.\n\n"
            "Part 1 – Basic network information: hostname, ipconfig, ipconfig /all. Record your IP address, "
            "subnet mask, default gateway and DNS servers. Ping your default gateway, google.com and 127.0.0.1.\n"
            "Part 2 – Troubleshooting: tracert google.com, nslookup example.com, pathping google.com. "
            "Where do delays occur?\n"
            "Part 3 – Network management: netstat, arp -a, getmac, tasklist. Which process uses a network connection?\n"
            "Part 4 – Reconnaissance of a target: use only the target your instructor gives you in the lab "
            "(or 127.0.0.1). Never test servers you are not authorized to test. Check reachability (ping), "
            "the path (tracert), the name (nslookup, ping -a) and common ports with telnet "
            "(21, 22, 23, 25, 53, 80, 443, 3389). Rate the risk of FTP, Telnet, HTTP and RDP and suggest how "
            "to secure the server.\n\n"
            "Flag: the TTL value in a ping reply hints at the operating system (64 = Linux/Unix, 128 = Windows). "
            "Run ping 127.0.0.1 on your Windows machine and build the flag from the TTL you see and the OS it "
            "indicates, all lowercase: NEXIS{ttl_<value>_<os>}"
        ),
        "writeup": (
            "CMD network commands: ipconfig shows addressing, ping tests reachability with ICMP, tracert lists the "
            "routers on the path, nslookup resolves names with DNS, netstat lists connections and listening ports, "
            "arp -a shows IP-to-MAC mappings, getmac shows the MAC address. The TTL in a ping reply starts from a "
            "default that depends on the operating system: about 64 for Linux and Unix, 128 for Windows, 255 for "
            "many network devices. Pinging the loopback address of a Windows computer shows the Windows default. "
            "Open FTP (21) and Telnet (23) send credentials in clear text; exposed RDP (3389) invites brute force. "
            "Recommend closing unused ports, a firewall, encrypted alternatives (SFTP, SSH) and VPN access for RDP."
        ),
    },
    {
        "title": "Windows Network Security Assessment",
        "category": "Network",
        "difficulty": "Medium",
        "points": 200,
        "flag": "NEXIS{445_smb_3389_rdp}",
        "description": (
            "Scenario: you joined a company's network security team. Run an initial security assessment of the "
            "Windows network using CMD and Nmap, then write a short security report. Use only the authorized lab "
            "network and instructor-approved targets.\n\n"
            "Stage 1 – Configuration and protocols: ipconfig /all, route print, arp -a. Record host name, IP, subnet "
            "mask, gateway, DNS, MAC and DHCP status. Test ping 127.0.0.1, your gateway, 8.8.8.8 and google.com, then "
            "tracert google.com. Use nslookup, nslookup -type=MX gmail.com and netstat -ano, and explain TCP vs UDP, "
            "DNS and ARP.\n"
            "Stage 2 – Discovery with Nmap: work out your network address, then nmap -sn <network>/24 to find live "
            "hosts. Scan a lab target with nmap -sT -p 1-1000 and nmap --top-ports 100, then nmap -sV to identify "
            "services and versions.\n"
            "Stage 3 – Exposure: nmap -sT -sV -O <target>. Match listening ports to processes with netstat -ano and "
            "tasklist /svc. Check the firewall with netsh advfirewall show allprofiles.\n"
            "Stage 4 – Report at least three findings with evidence, risk level and a recommended fix. "
            "An open port is not automatically a vulnerability.\n"
            "Bonus: nmap -sU --top-ports 20 and compare UDP with TCP results.\n\n"
            "Flag: the lab names two Windows services that are high risk when exposed to untrusted networks. "
            "Write them with their ports, lowest port first, all lowercase: NEXIS{<port>_<service>_<port>_<service>}"
        ),
        "writeup": (
            "Assessment method: collect configuration with ipconfig, route and arp; test connectivity and DNS; "
            "discover live hosts with an Nmap ping scan; scan TCP ports and identify services with version "
            "detection; map listening ports to processes with netstat and tasklist; review Windows Firewall "
            "profiles and rules. Open means a service accepts connections, closed means reachable with no "
            "listener, filtered means a firewall prevents a clear answer. The two Windows services the lab treats "
            "as high risk when exposed are Windows file sharing (SMB) and Remote Desktop (RDP); think about which "
            "well-known ports they use. Recommendations: disable unneeded services, restrict SMB, put RDP behind a "
            "VPN or firewall rules, and patch outdated service versions."
        ),
    },
    {
        "title": "Port Scanning with Zenmap & Nmap",
        "category": "Network",
        "difficulty": "Medium",
        "points": 200,
        "flag": "NEXIS{fast_100_full_65535}",
        "description": (
            "Use Zenmap, the graphical interface of Nmap, to run a first security scan of your own Windows computer. "
            "Target: 127.0.0.1 only. Do not scan other devices without permission.\n\n"
            "Setup: install Nmap, Npcap and Zenmap from nmap.org, find your IPv4 address with ipconfig, ping 127.0.0.1.\n"
            "Beginner: nmap 127.0.0.1 · nmap --open 127.0.0.1 · nmap -p 80 and -p 443 · "
            "nmap -p 80,443,3306,3389. What do open, closed and filtered mean?\n"
            "Intermediate: nmap -sV (services and versions) · nmap -p- and nmap -F (compare time and results) · "
            "nmap -O -Pn (OS detection; it may be unreliable on loopback).\n"
            "Advanced: nmap -sC · --script http-title / http-headers -p 80 · nmap -A -T3 -p 80,443 · "
            "nmap -sV --script vuln (no result does not prove the machine is safe).\n"
            "Save results with -oN, -oX and -oA, then compare Nmap with netstat -ano | findstr LISTENING and tasklist.\n"
            "Final project: fill the results table (open/closed ports, services, versions, NSE and vulnerability "
            "results) and write three security recommendations.\n\n"
            "Flag: -F and -p- scan a different number of TCP ports. Build the flag from the number of ports each "
            "option scans: NEXIS{fast_<ports scanned by -F>_full_<ports scanned by -p->}"
        ),
        "writeup": (
            "Nmap basics: a default scan checks the 1,000 most common TCP ports. -F (fast) scans a smaller list of the "
            "most common ports, and -p- scans every TCP port from 1 to the highest port number, so it takes much "
            "longer. --open shows only open ports, -p selects ports, -sV detects service versions, -O guesses the OS, "
            "-Pn skips host discovery, -sC runs the default NSE scripts, -A combines several detections, and "
            "--script vuln looks for vulnerability indicators. -oN, -oX and -oA save normal, XML and all formats. "
            "netstat -ano lists listening ports with process IDs, and tasklist maps a PID to a program."
        ),
    },
]


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        for lab in LABS:
            if db.scalar(select(Challenge).where(Challenge.title == lab["title"])):
                print("exists:", lab["title"])
                continue
            c = Challenge(title=lab["title"], description=lab["description"] + SCREENSHOTS, category=lab["category"],
                          difficulty=lab["difficulty"], points=lab["points"], flag_hash=hash_password(lab["flag"]))
            db.add(c)
            db.flush()
            db.add(Writeup(challenge_id=c.id, content=lab["writeup"], source="NEXIS network labs (course handouts)"))
            print("added:", lab["title"])
        db.commit()


if __name__ == "__main__":
    main()
