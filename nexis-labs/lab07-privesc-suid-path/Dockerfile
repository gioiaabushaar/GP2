FROM nexis-base-shell:latest
COPY src/checkproc.c /tmp/checkproc.c
RUN gcc -o /usr/local/bin/checkproc /tmp/checkproc.c && rm /tmp/checkproc.c && \
    chown root:root /usr/local/bin/checkproc && chmod 4755 /usr/local/bin/checkproc && \
    echo "NEXIS{suid_path_h1j4ck_pwn}" > /root/flag.txt && chmod 600 /root/flag.txt
