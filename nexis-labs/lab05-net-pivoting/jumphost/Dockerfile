# Jump host: reachable by the student (labnet) AND connected to the hidden internal net.
FROM debian:12-slim
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends openssh-server iproute2 curl && rm -rf /var/lib/apt/lists/*
RUN useradd -m -s /bin/bash devops && echo 'devops:D3vOps-2026' | chpasswd && mkdir -p /run/sshd && \
    echo 'Reminder: internal services live on the 10.10.0.0/24 management net.' > /home/devops/notes.txt && \
    chown devops:devops /home/devops/notes.txt
EXPOSE 22
CMD ["/usr/sbin/sshd","-D","-e"]
