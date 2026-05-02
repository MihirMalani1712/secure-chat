#!/usr/bin/env bash
# Generate a self-signed TLS certificate for SecureChat server.
# Usage: ./generate_certs.sh

set -euo pipefail

CERT_DIR="$(dirname "$0")/server/certs"
mkdir -p "$CERT_DIR"

openssl req -x509 -newkey rsa:4096 \
    -keyout "$CERT_DIR/server.key" \
    -out "$CERT_DIR/server.crt" \
    -days 365 \
    -nodes \
    -subj "/CN=SecureChat/O=NP-Project/C=IN"

echo "Certificate generated:"
echo "  $CERT_DIR/server.crt"
echo "  $CERT_DIR/server.key"
