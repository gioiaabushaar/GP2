# NEXIS UNI-11 (CY371 Lab 11) -- local pilot; not a production sandbox.
# Build from the repository root, so the shared verifier code is in the context:
#   docker build -t nexis-linux-uni11:v0.1 -f docker/linux/uni-11-shell-scripts/Dockerfile docker/linux
# Pin by digest after validation and security review.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1

RUN apt-get update \
 && apt-get install -y --no-install-recommends bash coreutils findutils gawk grep nano passwd python3 sed \
 && useradd --uid 10001 --user-group --create-home --shell /bin/bash student \
 && rm -rf /var/lib/apt/lists/*

COPY --chown=root:root _shared/safe_inspect.py _shared/run_script.py uni-11-shell-scripts/lab11_verifier.py /opt/nexis/

WORKDIR /home/student
USER 10001:10001

# The platform mounts an empty private tmpfs over the home directory. Fill it with the
# usual dotfiles, then run the command.
ENTRYPOINT ["/bin/bash", "-c", "cp -rT /etc/skel /home/student && exec \"$@\"", "start"]
CMD ["/bin/sleep", "3600"]
