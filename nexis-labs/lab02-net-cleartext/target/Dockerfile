# Target: SSH server. The 'operator' password is the one leaked in the capture.
FROM debian:12-slim
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends openssh-server && rm -rf /var/lib/apt/lists/*
RUN useradd -m -s /bin/bash operator && echo 'operator:Spr1ng!Water#2026' | chpasswd && \
    echo "NEXIS{cl34rt3xt_cr3ds_r3us3d}" > /home/operator/flag.txt && \
    chown operator:operator /home/operator/flag.txt && \
    mkdir -p /run/sshd
EXPOSE 22
CMD ["/usr/sbin/sshd","-D","-e"]
