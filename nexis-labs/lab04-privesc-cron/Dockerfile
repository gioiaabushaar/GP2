FROM nexis-base-shell:latest
# Root cron runs a world-writable script every minute.
RUN mkdir -p /opt/maint && \
    printf '%s\n' '#!/bin/sh' '# housekeeping task' 'date > /tmp/last_run' > /opt/maint/cleanup.sh && \
    chmod 777 /opt/maint/cleanup.sh && \
    echo '* * * * * root /opt/maint/cleanup.sh' > /etc/cron.d/maint && \
    chmod 644 /etc/cron.d/maint && \
    echo "NEXIS{wr1t4bl3_cr0n_r00t}" > /root/flag.txt && chmod 600 /root/flag.txt && \
    touch /etc/nexis-start-cron
