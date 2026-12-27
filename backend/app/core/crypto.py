import base64
import hashlib
import json
import logging
import secrets
from typing import Any
import httpx
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from app.core.config import settings


def _get_fernet() -> Fernet:
    # Derive a deterministic 32-byte Fernet key from KEY_ENCRYPTION_MASTER_SECRET
    digest = hashlib.sha256(settings.KEY_ENCRYPTION_MASTER_SECRET.encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_secret(plaintext: str) -> str:
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")


def generate_ed25519_keypair() -> tuple[str, str, str]:
    """Return (key_id, public_key_pem, encrypted_private_key_pem)."""
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()

    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")

    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")

    key_id = f"edv-key-{secrets.token_hex(6)}"
    return key_id, public_pem, encrypt_secret(private_pem)


def canonical_json_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sign_hash(document_hash: str, encrypted_private_key_pem: str) -> str:
    private_pem = decrypt_secret(encrypted_private_key_pem)
    private_key = serialization.load_pem_private_key(private_pem.encode("utf-8"), password=None)
    assert isinstance(private_key, Ed25519PrivateKey)
    sig = private_key.sign(document_hash.encode("utf-8"))
    return base64.b64encode(sig).decode("utf-8")


def verify_signature(document_hash: str, signature_b64: str, public_key_pem: str) -> bool:
    try:
        public_key = serialization.load_pem_public_key(public_key_pem.encode("utf-8"))
        assert isinstance(public_key, Ed25519PublicKey)
        sig = base64.b64decode(signature_b64.encode("utf-8"))
        public_key.verify(sig, document_hash.encode("utf-8"))
        return True
    except Exception:
        return False


logger = logging.getLogger(__name__)


class BlockchainAnchorService:
    """Optional modular blockchain anchoring interface (Hyperledger Fabric compatible).
    Stores only cryptographic hashes and credential identifiers — never PII.
    """

    def anchor_credential(self, verification_code: str, document_hash: str) -> str | None:
        if not settings.BLOCKCHAIN_ANCHOR_ENABLED:
            return None

        gateway_url = (settings.HYPERLEDGER_GATEWAY_URL or "").strip().rstrip("/")
        if gateway_url:
            try:
                resp = httpx.post(
                    f"{gateway_url}/anchor",
                    json={"verification_code": verification_code, "document_hash": document_hash},
                    timeout=5.0,
                )
                resp.raise_for_status()
                body = resp.json()
                tx_ref = body.get("tx_id") or body.get("transaction_id") or body.get("tx_ref")
                if tx_ref:
                    return str(tx_ref)
            except Exception as exc:
                logger.warning("Blockchain anchor gateway request failed: %s", exc)
                if settings.APP_ENV.lower() == "production":
                    return None

        # Deterministic local/dev anchor reference when gateway URL is not configured
        anchor_digest = hashlib.sha256(f"{verification_code}:{document_hash}".encode("utf-8")).hexdigest()[:24]
        return f"hlf-tx-{anchor_digest}"


blockchain_anchor = BlockchainAnchorService()
