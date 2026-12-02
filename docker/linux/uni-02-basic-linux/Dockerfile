
# NEXIS Linux Lab 02 -- LOCAL PILOT v0.2 ONLY; not a production sandbox.
# Pin by digest after validation and security review.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1

RUN apt-get update \
 && apt-get install -y --no-install-recommends bash coreutils findutils python3 passwd \
 && useradd --uid 10001 --user-group --create-home --shell /bin/bash student \
 && rm -rf /var/lib/apt/lists/*

# docker run mounts a PRIVATE tmpfs over /home/student; its contents start empty.
COPY --chown=root:root lab2_verifier.py /opt/nexis/lab2_verifier.py

WORKDIR /home/student
USER 10001:10001

CMD ["/bin/sleep", "3600"]
