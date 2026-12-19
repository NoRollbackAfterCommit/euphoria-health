#!/usr/bin/env bash
# Create the staging VM on Google Cloud. Run in Google Cloud Shell (already signed in):
#   bash create-vm.sh <PROJECT_ID> [ZONE]
set -euo pipefail
PROJECT=${1:?usage: create-vm.sh PROJECT_ID [ZONE]}
ZONE=${2:-asia-south1-a}          # Mumbai
REGION=${ZONE%-*}
VM=euphoria-staging

gcloud config set project "$PROJECT"
gcloud services enable compute.googleapis.com
gcloud compute addresses describe "$VM-ip" --region "$REGION" >/dev/null 2>&1 ||
  gcloud compute addresses create "$VM-ip" --region "$REGION"
IP=$(gcloud compute addresses describe "$VM-ip" --region "$REGION" --format='value(address)')

gcloud compute firewall-rules describe allow-web >/dev/null 2>&1 ||
  gcloud compute firewall-rules create allow-web --allow tcp:80,tcp:443 --target-tags web

gcloud compute instances describe "$VM" --zone "$ZONE" >/dev/null 2>&1 ||
  gcloud compute instances create "$VM" --zone "$ZONE" \
    --machine-type e2-standard-2 --boot-disk-size 40GB \
    --image-family ubuntu-2404-lts-amd64 --image-project ubuntu-os-cloud \
    --address "$IP" --tags web \
    --metadata startup-script='#!/bin/bash
command -v docker >/dev/null || (curl -fsSL https://get.docker.com | sh)'

echo "VM $VM ready at $IP"
echo "DNS: add A records  staging.euphoriainfotech.com -> $IP  (optional: staging-api, staging-app -> $IP)"
echo "No DNS yet? deploy with DOMAIN=sslip -> https://${IP//./-}.sslip.io"
echo "Next: bash deploy.sh <path-to-euphoria-health.bundle> $ZONE"
