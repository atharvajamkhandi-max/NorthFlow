#!/bin/bash
# Run from a dedicated checkout, with read-only repository access.
set -euo pipefail
cd "$(dirname "$0")/../.."
exec 9>.git/northflow.lock
flock -n 9 || exit 0
git fetch --depth=1 origin main
rev=$(git rev-parse FETCH_HEAD)
image=northflow:$rev
old=$(docker inspect -f '{{.Config.Image}}' northflow 2>/dev/null || true)
if [[ "$image" == "$old" && "$(docker inspect -f '{{.State.Health.Status}}' northflow)" == healthy ]]; then exit 0; fi
git archive "$rev" | docker build --label "org.opencontainers.image.revision=$rev" -t "$image" -f deploy/oracle/Dockerfile -
# Exercise the real landing page before replacing the running service.
docker run --rm --memory=4g "$image" python -c 'from streamlit.testing.v1 import AppTest; app=AppTest.from_file("app.py",default_timeout=120).run(); assert not app.exception, app.exception'
start() {
  docker run -d --name northflow --restart unless-stopped --memory=8g --log-opt max-size=10m --log-opt max-file=3 -p 127.0.0.1:8501:8501 "$1" || return 1
  for i in {1..30}; do
    if curl -fsS --max-time 2 http://127.0.0.1:8501/_stcore/health; then return 0; fi
    sleep 2
  done
  return 1
}
if [[ -n "$old" ]]; then docker stop northflow && docker rm northflow; fi
if ! start "$image"; then
  docker rm -f northflow || true
  if [[ -n "$old" ]]; then start "$old"; fi
  exit 1
fi
# Only retire earlier images from this dedicated repository.
for tag in $(docker image ls northflow --format '{{.Repository}}:{{.Tag}}'); do
  if [[ $tag =~ ^northflow:[a-f0-9]{40}$ && "$tag" != "$image" && "$tag" != "$old" ]]; then docker image rm "$tag" || true; fi
done
