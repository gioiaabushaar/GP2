# Target: FTP server with anonymous login enabled (misconfiguration).
FROM debian:12-slim
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends vsftpd && rm -rf /var/lib/apt/lists/*
RUN mkdir -p /srv/ftp/pub && \
    echo "NEXIS{anon_ftp_f1rst_st3p}" > /srv/ftp/pub/flag.txt && \
    echo "Welcome to CORP-FILESERVER. Internal use only." > /srv/ftp/pub/README.txt && \
    chown -R ftp:ftp /srv/ftp
COPY vsftpd.conf /etc/vsftpd.conf
EXPOSE 21 21000-21010
CMD ["vsftpd","/etc/vsftpd.conf"]
