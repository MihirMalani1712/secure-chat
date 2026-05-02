"""Server configuration constants."""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

HOST = "0.0.0.0"
PORT = 9443
MAX_CLIENTS = 50

# TLS certificate paths
CERT_FILE = os.path.join(BASE_DIR, "certs", "server.crt")
KEY_FILE = os.path.join(BASE_DIR, "certs", "server.key")

# User data store
USERS_FILE = os.path.join(BASE_DIR, "data", "users.json")

# File transfer
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
FILE_TRANSFER_THREADS = 4
DOWNLOAD_DIR = os.path.join(BASE_DIR, "data", "transfers")

# Rate limiting
MAX_MESSAGES_PER_SECOND = 10
RATE_LIMIT_WINDOW = 1.0  # seconds

# Default chatroom
DEFAULT_ROOM = "#general"
