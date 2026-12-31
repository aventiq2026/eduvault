"""Unified payment abstraction layer for Stripe, Paystack and Flutterwave.

Security rules:
- The frontend NEVER confirms a payment. Payments become `succeeded` only via
  (a) a signature-verified provider webhook, or (b) a server-side verification call
  to the provider API, or (c) the explicit development sandbox (disabled in production
  and whenever a live key for that provider is configured).
- Webhook amounts/currencies are cross-checked against the stored payment record.
"""
import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import settings

ZERO_DECIMAL_CURRENCIES = {"JPY", "KRW", "VND", "XAF", "XOF", "UGX", "RWF"}


def to_minor_units(amount: float, currency: str) -> int:
    if currency.upper() in ZERO_DECIMAL_CURRENCIES:
        return int(round(amount))
    return int(round(amount * 100))


@dataclass
class WebhookEvent:
    reference: str | None
    status: str | None  # "succeeded" | "failed" | None (ignored event)
    amount_minor: int | None
    currency: str | None
    provider_session_id: str | None = None


class PaymentProviderError(Exception):
    pass


class PaymentGatewayService:
    SUPPORTED_PROVIDERS = {"stripe", "paystack", "flutterwave"}

    PAYSTACK_COUNTRIES = {"nigeria", "ghana", "kenya", "south africa", "cote d'ivoire", "ng", "gh", "ke", "za", "ci"}
    FLUTTERWAVE_COUNTRIES = {
        "uganda", "tanzania", "rwanda", "cameroon", "zambia", "malawi", "senegal", "egypt",
        "ug", "tz", "rw", "cm", "zm", "mw", "sn", "eg",
    }

    # ------------------------------------------------------------------ routing
    def select_provider(self, country: str | None = None, preferred: str | None = None) -> str:
        c = (country or "").strip().lower()
        pref = (preferred or "").strip().lower()
        # Paystack for supported African markets; Flutterwave everywhere else (Stripe disabled when unconfigured/unsupported)
        if pref in {"paystack", "flutterwave"}:
            return pref
        if pref == "stripe" and self.has_live_key("stripe") and c not in {"nigeria", "ng"}:
            return "stripe"
        if c in self.PAYSTACK_COUNTRIES:
            return "paystack"
        return "flutterwave"

    def has_live_key(self, provider: str) -> bool:
        return bool(self._secret_key(provider))

    def sandbox_allowed(self, provider: str) -> bool:
        return settings.APP_ENV.lower() != "production" and not self.has_live_key(provider)

    def _secret_key(self, provider: str) -> str:
        return {
            "stripe": settings.STRIPE_SECRET_KEY,
            "paystack": settings.PAYSTACK_SECRET_KEY,
            "flutterwave": settings.FLUTTERWAVE_SECRET_KEY,
        }.get(provider, "")

    # ---------------------------------------------------------------- checkout
    def initialize_checkout(
        self,
        *,
        provider: str,
        amount: float,
        currency: str,
        customer_email: str,
        purpose: str,
        metadata: dict[str, Any],
        split_config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        provider = provider.lower()
        if provider not in self.SUPPORTED_PROVIDERS:
            raise ValueError(f"Unsupported payment provider: {provider}")
        currency = currency.upper()
        ref = f"EDV-{provider[:3].upper()}-{secrets.token_hex(8).upper()}"
        callback_url = f"{settings.FRONTEND_URL}/billing/checkout?provider={provider}&ref={ref}"

        split_summary: dict[str, Any] | None = None
        if split_config:
            fee_pct = max(0.0, min(50.0, float(split_config.get("platform_fee_percent", settings.DEFAULT_TRANSCRIPT_PLATFORM_FEE_PERCENT))))
            platform_fee = round(amount * (fee_pct / 100.0), 2)
            school_share = round(amount - platform_fee, 2)
            sub_id = (
                split_config.get("paystack_subaccount_code")
                if provider == "paystack"
                else split_config.get("flutterwave_subaccount_id")
                if provider == "flutterwave"
                else None
            )
            split_summary = {
                "platform_fee_percent": fee_pct,
                "platform_fee_amount": platform_fee,
                "institution_share_amount": school_share,
                "subaccount_id": sub_id,
            }

        base = {
            "provider": provider,
            "provider_reference": ref,
            "amount": amount,
            "currency": currency,
            "customer_email": customer_email,
            "purpose": purpose,
            "provider_session_id": None,
            "split": split_summary,
        }

        if not self.has_live_key(provider):
            if settings.APP_ENV.lower() == "production":
                raise PaymentProviderError(f"{provider} is not configured on this platform.")
            return {**base, "checkout_url": callback_url, "mode": "sandbox"}

        if provider == "paystack":
            data = self._paystack_initialize(ref, amount, currency, customer_email, callback_url, metadata, split_summary)
            return {**base, "checkout_url": data["authorization_url"], "mode": "live"}
        if provider == "flutterwave":
            data = self._flutterwave_initialize(ref, amount, currency, customer_email, callback_url, purpose, metadata, split_summary)
            return {**base, "checkout_url": data["link"], "mode": "live"}
        data = self._stripe_initialize(ref, amount, currency, customer_email, callback_url, purpose)
        return {**base, "checkout_url": data["url"], "provider_session_id": data["id"], "mode": "live"}

    def _paystack_initialize(self, ref, amount, currency, email, callback_url, metadata, split_summary=None) -> dict:
        payload: dict[str, Any] = {
            "email": email,
            "amount": to_minor_units(amount, currency),
            "currency": currency,
            "reference": ref,
            "callback_url": callback_url,
            "metadata": metadata,
        }
        if split_summary and split_summary.get("subaccount_id"):
            payload["subaccount"] = split_summary["subaccount_id"]
            payload["transaction_charge"] = to_minor_units(split_summary["platform_fee_amount"], currency)
        resp = httpx.post(
            "https://api.paystack.co/transaction/initialize",
            headers={"Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}"},
            json=payload,
            timeout=20,
        )
        body = resp.json()
        if resp.status_code >= 400 or not body.get("status"):
            raise PaymentProviderError(body.get("message", "Paystack initialization failed"))
        return body["data"]

    def _flutterwave_initialize(self, ref, amount, currency, email, callback_url, purpose, metadata, split_summary=None) -> dict:
        payload: dict[str, Any] = {
            "tx_ref": ref,
            "amount": amount,
            "currency": currency,
            "redirect_url": callback_url,
            "customer": {"email": email},
            "customizations": {"title": settings.APP_NAME, "description": purpose},
            "meta": metadata,
        }
        if split_summary and split_summary.get("subaccount_id"):
            payload["subaccounts"] = [
                {
                    "id": split_summary["subaccount_id"],
                    "transaction_charge_type": "percentage",
                    "transaction_charge": split_summary["platform_fee_percent"],
                }
            ]
        resp = httpx.post(
            "https://api.flutterwave.com/v3/payments",
            headers={"Authorization": f"Bearer {settings.FLUTTERWAVE_SECRET_KEY}"},
            json=payload,
            timeout=20,
        )
        body = resp.json()
        if resp.status_code >= 400 or body.get("status") != "success":
            raise PaymentProviderError(body.get("message", "Flutterwave initialization failed"))
        return body["data"]

    def _stripe_initialize(self, ref, amount, currency, email, callback_url, purpose) -> dict:
        resp = httpx.post(
            "https://api.stripe.com/v1/checkout/sessions",
            auth=(settings.STRIPE_SECRET_KEY, ""),
            data={
                "mode": "payment",
                "success_url": callback_url,
                "cancel_url": f"{callback_url}&cancelled=1",
                "customer_email": email,
                "client_reference_id": ref,
                "metadata[reference]": ref,
                "line_items[0][quantity]": "1",
                "line_items[0][price_data][currency]": currency.lower(),
                "line_items[0][price_data][unit_amount]": str(to_minor_units(amount, currency)),
                "line_items[0][price_data][product_data][name]": purpose[:250],
            },
            timeout=20,
        )
        body = resp.json()
        if resp.status_code >= 400:
            raise PaymentProviderError(body.get("error", {}).get("message", "Stripe initialization failed"))
        return body

    # -------------------------------------------------------- server-side verify
    def verify_transaction(self, provider: str, reference: str, provider_session_id: str | None = None) -> WebhookEvent:
        """Ask the provider directly for the authoritative transaction status."""
        provider = provider.lower()
        if not self.has_live_key(provider):
            raise PaymentProviderError("Live verification unavailable: provider key not configured.")
        if provider == "paystack":
            resp = httpx.get(
                f"https://api.paystack.co/transaction/verify/{reference}",
                headers={"Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}"},
                timeout=20,
            )
            data = resp.json().get("data") or {}
            status = "succeeded" if data.get("status") == "success" else ("failed" if data.get("status") in {"failed", "abandoned"} else None)
            return WebhookEvent(reference, status, data.get("amount"), (data.get("currency") or "").upper() or None)
        if provider == "flutterwave":
            resp = httpx.get(
                "https://api.flutterwave.com/v3/transactions/verify_by_reference",
                params={"tx_ref": reference},
                headers={"Authorization": f"Bearer {settings.FLUTTERWAVE_SECRET_KEY}"},
                timeout=20,
            )
            data = resp.json().get("data") or {}
            amt = data.get("amount")
            cur = (data.get("currency") or "").upper() or None
            status = "succeeded" if data.get("status") == "successful" else ("failed" if data.get("status") == "failed" else None)
            return WebhookEvent(reference, status, to_minor_units(float(amt), cur or "USD") if amt is not None else None, cur)
        if not provider_session_id:
            raise PaymentProviderError("Stripe verification requires the checkout session id.")
        resp = httpx.get(
            f"https://api.stripe.com/v1/checkout/sessions/{provider_session_id}",
            auth=(settings.STRIPE_SECRET_KEY, ""),
            timeout=20,
        )
        data = resp.json()
        status = "succeeded" if data.get("payment_status") == "paid" else None
        return WebhookEvent(data.get("client_reference_id") or reference, status, data.get("amount_total"), (data.get("currency") or "").upper() or None, provider_session_id)

    # ---------------------------------------------------------------- webhooks
    def verify_webhook_signature(self, provider: str, raw_body: bytes, signature_header: str | None) -> bool:
        if not signature_header:
            return False
        provider = provider.lower()
        if provider == "paystack":
            # Paystack signs with HMAC-SHA512 using the secret key (or configured webhook secret in dev)
            secret = (settings.PAYSTACK_SECRET_KEY or settings.PAYSTACK_WEBHOOK_SECRET).encode("utf-8")
            expected = hmac.new(secret, raw_body, hashlib.sha512).hexdigest()
            return hmac.compare_digest(expected, signature_header.strip())
        if provider == "stripe":
            return self._verify_stripe_signature(raw_body, signature_header)
        if provider == "flutterwave":
            return hmac.compare_digest(settings.FLUTTERWAVE_WEBHOOK_HASH, signature_header.strip())
        return False

    def _verify_stripe_signature(self, raw_body: bytes, header: str, tolerance_seconds: int = 300) -> bool:
        """Stripe scheme: header `t=<ts>,v1=<hex>`; signed payload is `<ts>.<raw_body>` (HMAC-SHA256)."""
        try:
            parts = dict(item.split("=", 1) for item in header.split(","))
            ts = int(parts["t"])
            sig = parts["v1"]
        except Exception:
            return False
        if abs(time.time() - ts) > tolerance_seconds:
            return False
        signed = f"{ts}.".encode("utf-8") + raw_body
        expected = hmac.new(settings.STRIPE_WEBHOOK_SECRET.encode("utf-8"), signed, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, sig)

    def parse_webhook_event(self, provider: str, data: dict[str, Any]) -> WebhookEvent:
        provider = provider.lower()
        if provider == "paystack":
            event = data.get("event")
            d = data.get("data") or {}
            status = "succeeded" if event == "charge.success" else ("failed" if event in {"charge.failed"} else None)
            return WebhookEvent(d.get("reference"), status, d.get("amount"), (d.get("currency") or "").upper() or None)
        if provider == "flutterwave":
            d = data.get("data") or {}
            st = d.get("status")
            status = "succeeded" if st == "successful" else ("failed" if st == "failed" else None)
            amt = d.get("amount")
            cur = (d.get("currency") or "").upper() or None
            return WebhookEvent(d.get("tx_ref"), status, to_minor_units(float(amt), cur or "USD") if amt is not None else None, cur)
        # stripe
        etype = data.get("type")
        obj = (data.get("data") or {}).get("object") or {}
        status = None
        if etype == "checkout.session.completed" and obj.get("payment_status") == "paid":
            status = "succeeded"
        elif etype in {"checkout.session.expired", "checkout.session.async_payment_failed"}:
            status = "failed"
        return WebhookEvent(
            obj.get("client_reference_id") or (obj.get("metadata") or {}).get("reference"),
            status,
            obj.get("amount_total"),
            (obj.get("currency") or "").upper() or None,
            obj.get("id"),
        )


payment_gateway = PaymentGatewayService()
