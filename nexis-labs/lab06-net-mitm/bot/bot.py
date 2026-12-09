import ftplib, time
while True:
    try:
        f = ftplib.FTP("target", timeout=10)
        f.login("svc_backup", "B@ckup-Srv!ce2026")   # cleartext on the wire
        f.quit()
    except Exception:
        pass
    time.sleep(20)
