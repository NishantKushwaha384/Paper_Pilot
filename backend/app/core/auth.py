import hashlib
import hmac
import time

SESSION_TTL_SECONDS = 7 * 24 * 60 * 60


def create_session_token(secret: str, now: int | None = None) -> str:
    expires_at = (int(time.time()) if now is None else now) + SESSION_TTL_SECONDS
    payload = str(expires_at)
    signature = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{signature}"


def is_valid_session_token(
    token: str | None,
    secret: str,
    now: int | None = None,
) -> bool:
    if token is None:
        return False
    try:
        expires_text, signature = token.rsplit(".", 1)
        expires_at = int(expires_text)
    except ValueError:
        return False
    except TypeError:
        return False

    current_time = int(time.time()) if now is None else now
    if expires_at <= current_time:
        return False

    expected = hmac.new(secret.encode(), expires_text.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
