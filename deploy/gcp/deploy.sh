#!/usr/bin/env bash
# Ship the code to the staging VM and start it. Run in Cloud Shell after create-vm.sh:
#   bash deploy.sh <euphoria-health.bundle | path to repo checkout> [ZONE] [DOMAIN]
# DOMAIN defaults to staging.euphoriainfotech.com (needs an A record to the VM IP); pass "sslip" to use <ip>.sslip.io.
# Re-run any time to deploy a newer version; data is kept.
set -euo pipefail
SRC=${1:?usage: deploy.sh BUNDLE_OR_REPO [ZONE]}
ZONE=${2:-asia-south1-a}; REGION=${ZONE%-*}; VM=euphoria-staging
IP=$(gcloud compute addresses describe "$VM-ip" --region "$REGION" --format='value(address)')
DOMAIN=${3:-staging.euphoriainfotech.com}
SITE=$([ "$DOMAIN" = sslip ] && echo "${IP//./-}.sslip.io" || echo "$DOMAIN")

WORK=$(mktemp -d)
if [ -f "$SRC" ]; then git clone -q "$SRC" "$WORK/app"; else git -C "$SRC" archive HEAD | (mkdir "$WORK/app" && tar -x -C "$WORK/app"); fi
tar -C "$WORK/app" --exclude=.git --exclude=mobile --exclude=e2e --exclude=docs/design-pack -czf "$WORK/app.tgz" .

gcloud compute scp --zone "$ZONE" "$WORK/app.tgz" "$VM":/tmp/app.tgz
gcloud compute ssh "$VM" --zone "$ZONE" --command "set -e
until command -v docker >/dev/null; do echo waiting for docker; sleep 5; done
sudo mkdir -p /opt/euphoria && sudo tar -xzf /tmp/app.tgz -C /opt/euphoria
cd /opt/euphoria/deploy/staging
if [ ! -f .env ]; then
  sudo cp env.example .env
  sudo sed -i \"s#^SITE_ADDRESS=.*#SITE_ADDRESS=$SITE#; s#^DB_PASSWORD=.*#DB_PASSWORD=\$(openssl rand -hex 16)#; s#^EH_JWT_SECRET=.*#EH_JWT_SECRET=\$(openssl rand -hex 32)#\" .env
fi
# A Google Cloud VM is a cloud deployment: older .env files predate this setting.
grep -q '^EH_DEPLOYMENT=' .env || echo 'EH_DEPLOYMENT=cloud' | sudo tee -a .env >/dev/null
sudo docker compose -f docker-compose.yml --env-file .env up -d --build
sudo docker compose -f docker-compose.yml ps"
echo "Staging: https://$SITE   (demo sign-in 9000000000, code 123456)"
