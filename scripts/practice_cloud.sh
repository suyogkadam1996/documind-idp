#!/usr/bin/env bash
# Start the practice cloud: Floci, a free copy of AWS that runs on this computer (MIT licence).
#
#     bash scripts/practice_cloud.sh
#
# It listens only on this computer. Everything in it is gone when it stops; "terraform apply" builds
# it again.
set -euo pipefail

if ! docker ps --format '{{.Names}}' | grep -qx practice-cloud; then
    docker rm -f practice-cloud >/dev/null 2>&1 || true
    docker run -d --name practice-cloud -p 127.0.0.1:4566:4566 floci/floci:2.7.0 >/dev/null
fi
for attempt in $(seq 1 30); do
    if curl -fsS --noproxy localhost http://localhost:4566/_floci/health >/dev/null 2>&1; then
        echo "The practice cloud is running on http://localhost:4566"
        exit 0
    fi
    sleep 2
done
echo "The practice cloud doesn't answer:"
docker logs --tail 20 practice-cloud
exit 1
