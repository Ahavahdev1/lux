# -*- coding: utf-8 -*-
"""Autenticacao deterministica: PBKDF2-HMAC-SHA256 + Token HMAC-SHA256 + RBAC."""
import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Dict, Optional

_ITER = 120_000


def hash_password(password: str, salt_hex: Optional[str] = None) -> str:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITER)
    return f"{salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    if "$" not in stored:
        return False
    salt_hex, dk_hex = stored.split("$", 1)
    cand = hash_password(password, salt_hex=salt_hex).split("$", 1)[1]
    return hmac.compare_digest(cand, dk_hex)


def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode("ascii").rstrip("=")


def _b64d(s: str) -> bytes:
    pad = "=" * ((4 - len(s) % 4) % 4)
    return base64.urlsafe_b64decode(s + pad)


def create_token(username: str, role: str, secret: str, ttl_sec: int = 3600) -> str:
    payload = {"sub": username, "role": role, "exp": int(time.time()) + ttl_sec}
    raw = _b64e(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(secret.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).digest()
    return f"{raw}.{_b64e(sig)}"


def verify_token(token: str, secret: str) -> Optional[Dict[str, Any]]:
    if not token or "." not in token:
        return None
    raw, sig_b64 = token.split(".", 1)
    expected = _b64e(hmac.new(secret.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(sig_b64, expected):
        return None
    try:
        payload = json.loads(_b64d(raw).decode("utf-8"))
    except Exception:
        return None
    if int(payload.get("exp", 0)) < int(time.time()):
        return None
    return payload
