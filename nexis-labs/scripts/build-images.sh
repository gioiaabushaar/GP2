#!/usr/bin/env bash
# Build the two shared base images once; lab composes reference them.
set -e
cd "$(dirname "$0")/.."
docker build -t nexis-attacker:latest   _shared/attacker
docker build -t nexis-base-shell:latest _shared/base-shell
echo "Shared images built. Now any lab:  docker compose -f <lab>/docker-compose.yml up --build"
