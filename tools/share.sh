#!/bin/sh
# Makes a public link to the app running on this computer, using the free Pinggy service.
# Start the app first (python -m backend.api), then run:  sh tools/share.sh
# Copy the https link it prints. Press Control-C to stop sharing.
#
# Good to know: a free link stops after about 60 minutes, and it contains your internet (IP) address.
# Nothing is downloaded. Your Mac username, SSH keys and SSH settings are not sent.
cd "$(dirname "$0")/.." && mkdir -p var
exec ssh -F /dev/null -T -p 443 \
  -o PubkeyAuthentication=no -o IdentitiesOnly=yes -o IdentityAgent=none \
  -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=var/share_known_hosts \
  -o ServerAliveInterval=30 -o ExitOnForwardFailure=yes \
  -R 0:127.0.0.1:8000 guest@free.pinggy.io
