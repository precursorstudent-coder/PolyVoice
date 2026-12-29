"""ZEGO Token04 identity-token generation.

Implements the Token04 wire format documented by ZEGOCLOUD. Keep this module
server-side: the ServerSecret must never be exposed to browser code.
"""
from __future__ import annotations

import base64
import json
import secrets
import struct
import time

from Crypto.Cipher import AES
from Crypto.Util.Padding import pad


def generate_token04(app_id: int, user_id: str, server_secret: str,
                     effective_time_in_seconds: int = 3600,
                     payload: str = "") -> str:
    """Return a ZEGO Token04 identity token or raise ValueError."""
    try:
        app_id = int(app_id)
    except (TypeError, ValueError) as exc:
        raise ValueError("ZEGO App ID must be an integer.") from exc
    if not 0 < app_id <= 0xFFFFFFFF:
        raise ValueError("ZEGO App ID must be a valid unsigned 32-bit integer.")
    if not isinstance(user_id, str) or not user_id or len(user_id.encode("utf-8")) > 64:
        raise ValueError("ZEGO user ID must contain 1–64 UTF-8 bytes.")
    if not isinstance(server_secret, str) or len(server_secret.encode("utf-8")) != 32:
        raise ValueError("ZEGO Server Secret must be exactly 32 bytes.")
    if not isinstance(effective_time_in_seconds, int) or not 1 <= effective_time_in_seconds <= 86400:
        raise ValueError("Token validity must be between 1 and 86400 seconds.")

    now = int(time.time())
    expire_time = now + effective_time_in_seconds
    token_data = {
        "app_id": app_id,
        "user_id": user_id,
        "nonce": secrets.randbelow(0x7FFFFFFF) + 1,
        "ctime": now,
        "expire": expire_time,
        "payload": payload or "",
    }
    plaintext = json.dumps(token_data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    iv = secrets.token_bytes(16)
    cipher = AES.new(server_secret.encode("utf-8"), AES.MODE_CBC, iv)
    encrypted = cipher.encrypt(pad(plaintext, AES.block_size))

    # Token04 binary layout: expiry(uint64 BE), IV length(uint16 BE), IV,
    # encrypted payload length(uint16 BE), encrypted payload.
    if len(encrypted) > 0xFFFF:
        raise ValueError("Token payload is too large.")
    packed = struct.pack(">QH", expire_time, len(iv)) + iv
    packed += struct.pack(">H", len(encrypted)) + encrypted
    return "04" + base64.b64encode(packed).decode("ascii")
