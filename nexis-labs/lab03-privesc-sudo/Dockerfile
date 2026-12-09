FROM nexis-base-shell:latest
# Misconfiguration: student may run find as root with no password.
RUN echo 'student ALL=(root) NOPASSWD: /usr/bin/find' > /etc/sudoers.d/student && \
    chmod 440 /etc/sudoers.d/student && \
    echo "NEXIS{sud0_f1nd_gtf0b1ns}" > /root/flag.txt && chmod 600 /root/flag.txt
