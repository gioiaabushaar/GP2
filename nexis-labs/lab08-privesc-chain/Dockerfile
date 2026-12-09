FROM nexis-base-shell:latest
# Stage 1: a second user's password leaks in student's shell history.
RUN useradd -m -s /bin/bash developer && echo 'developer:Dev3l0per!99' | chpasswd && \
    printf '%s\n' 'ls -la' 'cat /etc/hostname' \
      'mysql -u developer -pDev3l0per!99 -h db.internal nexis' 'clear' \
      > /home/student/.bash_history && \
    chown student:student /home/student/.bash_history && chmod 644 /home/student/.bash_history
# Stage 2: developer can write into /opt/app; root cron archives it with a wildcard (tar injection).
RUN mkdir -p /opt/app /var/backups && chown developer:developer /opt/app && \
    echo 'build.log' > /opt/app/build.log && chown developer:developer /opt/app/build.log && \
    echo '* * * * * root cd /opt/app && tar czf /var/backups/app.tgz *' > /etc/cron.d/appbackup && \
    chmod 644 /etc/cron.d/appbackup && \
    echo "NEXIS{ch41n_h1st0ry_t4r_wildc4rd}" > /root/flag.txt && chmod 600 /root/flag.txt && \
    touch /etc/nexis-start-cron
