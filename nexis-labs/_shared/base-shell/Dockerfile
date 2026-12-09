# NEXIS privesc base: in-browser shell (ttyd) that drops the student onto the target
# as a low-privilege user. PrivEsc labs extend this image and add their misconfiguration.
FROM debian:12-slim
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      sudo cron procps nano vim-tiny less binutils ltrace gcc file \
      iproute2 ca-certificates wget \
    && rm -rf /var/lib/apt/lists/*
RUN ARCH="$(dpkg --print-architecture)"; \
    case "$ARCH" in amd64) T=x86_64;; arm64) T=aarch64;; *) T=x86_64;; esac; \
    wget -qO /usr/local/bin/ttyd "https://github.com/tsl0922/ttyd/releases/download/1.7.7/ttyd.${T}" \
      && chmod +x /usr/local/bin/ttyd
RUN useradd -m -s /bin/bash student && echo 'student:student' | chpasswd
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh
EXPOSE 7681
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
