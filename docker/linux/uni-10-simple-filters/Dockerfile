# NEXIS UNI-10 (CY371 Lab 10) -- local pilot; not a production sandbox.
# Build from the repository root, so the shared verifier code is in the context:
#   docker build -t nexis-linux-uni10:v0.1 -f docker/linux/uni-10-simple-filters/Dockerfile docker/linux
# Pin by digest after validation and security review.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1

RUN apt-get update \
 && apt-get install -y --no-install-recommends bash coreutils diffutils findutils passwd python3 \
 && useradd --uid 10001 --user-group --create-home --shell /bin/bash student \
 && mkdir /etc/skel/Desktop \
 && rm -rf /var/lib/apt/lists/*

COPY --chown=root:root _shared/safe_inspect.py uni-10-simple-filters/lab10_verifier.py /opt/nexis/

WORKDIR /home/student
USER 10001:10001

# The platform mounts an empty private tmpfs over the home directory. Fill it with the
# usual dotfiles and the Desktop directory the lab works in, then run the command.
ENTRYPOINT ["/bin/bash", "-c", "cp -rT /etc/skel /home/student && exec \"$@\"", "start"]
CMD ["/bin/sleep", "3600"]
