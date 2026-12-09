# Lab 08 — Chained Escalation (Hard) · Privilege Escalation

تبدأ كـ `student`. الوصول إلى root يمرّ بمرحلتين: اكتشف بيانات مستخدم آخر أولاً،
ثم استغل مهمة مجدولة تعمل كـ root.

## تلميحات (للـ AI Mentor)
### المرحلة 1
1. المستخدمون يتركون آثاراً في ملفات التاريخ والإعدادات: افحص `~/.bash_history`.
2. انتقل للمستخدم الآخر: `su developer`.
### المرحلة 2
3. كـ `developer`، أي مجلد تملك الكتابة فيه؟ وأي cron يعمل كـ root عليه؟
4. الأمر `tar * ` مع wildcard قابل للحقن عبر `--checkpoint` و`--checkpoint-action=exec`.
5. أنشئ ملفات بأسماء خيارات tar داخل `/opt/app` وانتظر دورة الـ cron.
