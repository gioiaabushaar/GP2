# NEXIS UNI-05 (CY371 Lab 5) -- local pilot; not a production sandbox.
# Build from the repository root, so the shared verifier code is in the context:
#   docker build -t nexis-linux-uni05:v0.1 -f docker/linux/uni-05-file-system/Dockerfile docker/linux
# Pin by digest after validation and security review.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1

RUN apt-get update \
 && apt-get install -y --no-install-recommends bash coreutils findutils gzip passwd python3 tar \
 && useradd --uid 10001 --user-group --create-home --shell /bin/bash student \
 && mkdir /etc/skel/Documents \
 && rm -rf /var/lib/apt/lists/*

COPY --chown=root:root _shared/safe_inspect.py uni-05-file-system/lab5_verifier.py /opt/nexis/

WORKDIR /home/student
USER 10001:10001

# The platform mounts an empty private tmpfs over the home directory. Fill it with the
# usual dotfiles and the Documents directory the lab starts from, then run the command.
ENTRYPOINT ["/bin/bash", "-c", "cp -rT /etc/skel /home/student && exec \"$@\"", "start"]
CMD ["/bin/sleep", "3600"]
