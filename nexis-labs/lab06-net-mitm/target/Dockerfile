# Target: cleartext FTP. Credentials for svc_backup are what the bot keeps sending.
FROM debian:12-slim
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends vsftpd && rm -rf /var/lib/apt/lists/*
RUN useradd -m -d /srv/backup -s /usr/sbin/nologin svc_backup && \
    echo 'svc_backup:B@ckup-Sr v!ce2026' | sed 's/ //g' | chpasswd && \
    echo "NEXIS{arp_sp00f_mitm_capture}" > /srv/backup/flag.txt && \
    chown -R svc_backup:svc_backup /srv/backup
COPY vsftpd.conf /etc/vsftpd.conf
EXPOSE 21 21000-21010
CMD ["vsftpd","/etc/vsftpd.conf"]
