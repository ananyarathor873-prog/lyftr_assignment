import hmac
import hashlib

def verify_signature(secret: str, body: bytes, signature: str) -> bool:
    """
    Compares X-Signature header with HMAC-SHA256 of request body
    """
    expected_signature = hmac.new(
        secret.encode(),   # WEBHOOK_SECRET
        body,              # raw request body bytes
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected_signature, signature)
