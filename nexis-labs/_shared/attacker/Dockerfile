# NEXIS shared attacker box: browser terminal (ttyd) + pentest tooling.
# Used by network labs. Student opens ttyd in the browser and works from here.
FROM debian:12-slim

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      nmap netcat-openbsd tcpdump dsniff iproute2 iputils-ping net-tools \
      openssh-client ftp telnet curl wget python3 python3-pip \
      binutils ltrace less vim-tiny procps ca-certificates tshark \
    && rm -rf /var/lib/apt/lists/*

# ttyd (static) for the in-browser terminal
RUN ARCH="$(dpkg --print-architecture)"; \
    case "$ARCH" in amd64) T=x86_64;; arm64) T=aarch64;; *) T=x86_64;; esac; \
    wget -qO /usr/local/bin/ttyd "https://github.com/tsl0922/ttyd/releases/download/1.7.7/ttyd.${T}" \
      && chmod +x /usr/local/bin/ttyd

RUN useradd -m -s /bin/bash student && echo 'student:student' | chpasswd
WORKDIR /home/student
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh
EXPOSE 7681
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
