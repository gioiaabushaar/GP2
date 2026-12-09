# NEXIS — 8 Hands-on Labs (Network + Privilege Escalation)

لابات عملية جاهزة للمنصة: **4 Network** و**4 Privilege Escalation** بمستويات متدرجة.

## طريقة الوصول المعتمدة (Access model)
الطالب يعمل من **طرفية داخل المتصفّح (ttyd)** — تتكامل مباشرة مع منصة NEXIS، بدون SSH أو VPN من طرف الطالب. نمطان:

- **Network labs (01,02,05,06):** حاوية `attacker` فيها الأدوات والطرفية، والأهداف على شبكة Docker داخلية معزولة (`internal: true`). الطالب يفحص ويهاجم الأهداف من الطرفية.
- **PrivEsc labs (03,04,07,08):** حاوية واحدة، الطرفية تُدخِل الطالب كمستخدم محدود الصلاحية، والهدف الوصول إلى root وقراءة `/root/flag.txt`.

كل لاب يبدأ بـ `docker compose` مستقل per-session، ومنفذ الطرفية `7681` يربطه مدير اللابات (كود حسام) بجلسة الطالب.

## التشغيل
```bash
bash scripts/build-images.sh                               # مرة واحدة: يبني الصورتين المشتركتين
docker compose -f lab01-net-recon/docker-compose.yml up --build
# افتح طرفية الطالب على منفذ attacker/lab 7681
```

## ملاحظات لمدير اللابات (حسام)
- النمط الحالي يشغّل حاوية واحدة؛ لابات **05 و06** تحتاج **compose بعدة حاويات وشبكتين**، ولاب **06** يحتاج `cap_add: [NET_RAW, NET_ADMIN]`. لازم الـ lab manager يدعم إطلاق compose stack كامل، مش صورة مفردة.
- الشبكات `internal: true` (لا إنترنت). لاب 05 فيه شبكتان: `labnet` (الطالب) و`mgmtnet` (داخلية مخفية).

## الربط بقاعدة البيانات
`labs.json` فيه بيانات كل لاب (العنوان، التصنيف، الصعوبة، النقاط، العلم، الصورة).
`scripts/seed_labs.py` يُدرج الـ Challenges والـ Writeups في قاعدة NEXIS (شغّله من داخل الـ backend الكامل). **انتبه:** السكربت يخزّن `sha256(flag)` — وحّد طريقة الـ hash مع وحدة الـ challenges إن كانت مختلفة.

## الأعلام (للمدرّس فقط)
موجودة في `labs.json` وفي `solution.md` داخل كل لاب. الـ `solution.md` أيضاً مصدر جاهز لتلميحات الـ AI Mentor تبع جويا.

## الفهرس
| # | Lab | التصنيف | الصعوبة |
|---|-----|---------|---------|
| 01 | Anonymous FTP Recon | Network | Easy |
| 02 | Cleartext Credentials | Network | Medium |
| 05 | Pivoting (SSH Tunnel) | Network | Hard |
| 06 | ARP Spoofing / MITM | Network | Hard |
| 03 | Sudo Misconfiguration | PrivEsc | Easy |
| 04 | Writable Cron Job | PrivEsc | Medium |
| 07 | SUID + PATH Hijacking | PrivEsc | Hard |
| 08 | Chained Escalation | PrivEsc | Hard |
