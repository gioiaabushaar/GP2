# Lab 03 — Sudo Misconfiguration (Easy) · Privilege Escalation

أنت المستخدم `student`. العلم في `/root/flag.txt` ولا تملك صلاحية قراءته.
افحص ما الذي يُسمح لك تشغيله بصلاحيات أعلى، واستغلّه للوصول إلى root.

## تلميحات (للـ AI Mentor)
1. `sudo -l` — ما البرنامج المسموح بلا كلمة مرور؟
2. راجع GTFOBins لهذا البرنامج.
3. `find` يستطيع تنفيذ أوامر عبر `-exec`.
