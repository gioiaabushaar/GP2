# Lab 02 — Cleartext Credentials (Medium) · Network

التقطت أداة المراقبة ملف `~/capture.pcap` لجلسة قديمة على بروتوكول غير مشفّر.
استخرج بيانات الدخول من الالتقاط واستخدمها للوصول إلى الخادم `target` عبر SSH.

**العلم (Flag):** في المجلد الرئيسي للمستخدم على `target`.

## تلميحات (للـ AI Mentor)
1. البروتوكولات مثل FTP ترسل كلمة المرور نصاً صريحاً: `tcpdump -r capture.pcap -A` أو `strings capture.pcap`.
2. ابحث عن سطري `USER` و`PASS`.
3. نفس بيانات الدخول تُستخدم على SSH: `ssh operator@target`.
