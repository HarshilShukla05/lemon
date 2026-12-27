#!/usr/bin/env bash
# Creates Lemon's call server in Google Cloud. Run it again after a change: it creates only what is missing.
#   PROJECT=my-project DOMAIN=call.example.com ./create.sh
# It costs about $11.50 a month (e2-micro in Mumbai, a public address, 10 GB of disk; list prices of 2026-12-27).
set -euo pipefail
: "${PROJECT:?the Google Cloud project, with billing on}" "${DOMAIN:?the address of the call server}"
REGION=${REGION:-asia-south1} ZONE=${ZONE:-asia-south1-a}
here=$(cd "$(dirname "$0")" && pwd)
g() { gcloud --project "$PROJECT" --quiet "$@"; }
have() { g "$@" >/dev/null 2>&1; }

g services enable compute.googleapis.com secretmanager.googleapis.com iap.googleapis.com
# In a new project, a service that was just turned on can refuse for a minute or two.
for _ in $(seq 20); do have secrets list && have compute networks list && break; sleep 10; done

# The key that signs the tickets. It is made here once, and it lives only in Secret Manager.
if ! have secrets describe livekit-keys; then
  g secrets create livekit-keys --replication-policy=user-managed --locations="$REGION"
  # "name: secret", the format of LiveKit
  printf 'lemon%s: %s\n' "$(openssl rand -hex 4)" "$(openssl rand -hex 32)" | g secrets versions add livekit-keys --data-file=-
fi

# The server has its own identity, and that identity can read this one secret and nothing else.
robot="call-server@$PROJECT.iam.gserviceaccount.com"
have iam service-accounts describe "$robot" || g iam service-accounts create call-server --display-name="Lemon's call server"
for _ in 1 2 3 4 5 6; do # a new identity needs a few seconds before others can see it
  g secrets add-iam-policy-binding livekit-keys --member="serviceAccount:$robot" --role=roles/secretmanager.secretAccessor >/dev/null && break
  sleep 5
done

# Its own network. Only four ports are open to the world, and SSH works only through Google's own login (IAP).
have compute networks describe lemon || g compute networks create lemon --subnet-mode=custom
have compute networks subnets describe lemon --region="$REGION" ||
  g compute networks subnets create lemon --network=lemon --region="$REGION" --range=10.10.0.0/28
have compute firewall-rules describe lemon-calls ||
  g compute firewall-rules create lemon-calls --network=lemon --source-ranges=0.0.0.0/0 --target-tags=call-server \
    --allow=tcp:80,tcp:443,tcp:7881,udp:7882 --description="80: certificate, 443: signals, 7881 and 7882: sound"
have compute firewall-rules describe lemon-ssh ||
  g compute firewall-rules create lemon-ssh --network=lemon --source-ranges=35.235.240.0/20 --target-tags=call-server --allow=tcp:22

have compute addresses describe call-server --region="$REGION" || g compute addresses create call-server --region="$REGION"
address=$(g compute addresses describe call-server --region="$REGION" --format='value(address)')

have compute instances describe call-server --zone="$ZONE" ||
  g compute instances create call-server --zone="$ZONE" --machine-type=e2-micro --tags=call-server \
    --subnet=lemon --address="$address" --service-account="$robot" --scopes=cloud-platform \
    --image-family=debian-13 --image-project=debian-cloud --boot-disk-size=10GB --boot-disk-type=pd-standard \
    --shielded-secure-boot --metadata=enable-oslogin=TRUE,domain="$DOMAIN" \
    --metadata-from-file=startup-script="$here/startup.sh"

echo "Ready. Add this DNS record (in Cloudflare: 'DNS only', the grey cloud):  $DOMAIN  A  $address"
