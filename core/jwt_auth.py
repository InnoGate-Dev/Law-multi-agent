"""
core/jwt_auth.py
----------------
JWT authentication middleware for the LawAI agent.

The Next.js frontend mints a signed JWT (AGENT_JWT_SECRET) at login time
that encodes the user's subscription plan and team membership.  Every chat
endpoint must call verify_agent_token() to authenticate the request before
dispatching to the LLM.

Payload structure
-----------------
{
    "userId":           int,
    "subscriptionType": "free" | "pro-individual" | "pro-team",
    "isTeamMember":     bool,
    "exp":              unix-timestamp
}
"""

from __future__ import annotations

import jwt
from fastapi import Request, HTTPException

from config import AGENT_JWT_SECRET
from core.logger import get_logger

logger = get_logger(__name__)

# Valid subscription types recognised by the system
VALID_SUBSCRIPTION_TYPES = {"free", "pro-individual", "pro-team"}

# Plans that unlock Pro features (reasoning workflow, higher token limits)
PRO_SUBSCRIPTION_TYPES = {"pro-individual", "pro-team"}


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def verify_agent_token(request: Request) -> dict:
    """
    Extract and verify the Bearer JWT from the Authorization header.

    Returns the decoded payload dict on success.
    Raises:
        HTTP 401 — missing / malformed / expired token
        HTTP 403 — unknown subscription type in payload
    """
    auth_header: str = request.headers.get("Authorization", "")

    if not auth_header.startswith("Bearer "):
        logger.warning(
            "Auth failed — missing/malformed Authorization header | path=%s",
            request.url.path,
        )
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid Authorization header. Expected: Bearer <token>"
        )

    token = auth_header[7:].strip()

    if not token:
        logger.warning("Auth failed — empty bearer token | path=%s", request.url.path)
        raise HTTPException(status_code=401, detail="Empty bearer token")

    if not AGENT_JWT_SECRET:
        # Server is misconfigured — fail closed
        logger.error("AGENT_JWT_SECRET is not configured — rejecting all auth requests.")
        raise HTTPException(
            status_code=500,
            detail="Server JWT secret not configured"
        )

    try:
        payload: dict = jwt.decode(
            token,
            AGENT_JWT_SECRET,
            algorithms=["HS256"],
            options={"require": ["exp", "userId", "subscriptionType"]},
        )
    except jwt.ExpiredSignatureError:
        logger.warning("Auth failed — expired token | path=%s", request.url.path)
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.InvalidTokenError as exc:
        logger.warning("Auth failed — invalid token | path=%s | reason=%s", request.url.path, exc)
        raise HTTPException(status_code=401, detail=f"Invalid token: {exc}")

    sub_type = payload.get("subscriptionType", "")
    if sub_type not in VALID_SUBSCRIPTION_TYPES:
        logger.warning(
            "Auth failed — unknown subscription type '%s' | user=%s | path=%s",
            sub_type, payload.get("userId"), request.url.path,
        )
        raise HTTPException(
            status_code=403,
            detail=f"Unknown subscription type in token: '{sub_type}'"
        )

    logger.debug(
        "Auth OK — user=%s plan=%s | path=%s",
        payload.get("userId"), sub_type, request.url.path,
    )
    return payload


def require_pro(payload: dict) -> None:
    """
    Raise HTTP 403 if the subscription is not a Pro tier.
    Call this *after* verify_agent_token().

    Pro tiers: 'pro-individual', 'pro-team'
    """
    sub_type: str = payload.get("subscriptionType", "free")
    if sub_type not in PRO_SUBSCRIPTION_TYPES:
        logger.warning(
            "Pro gate rejected — user=%s plan='%s'",
            payload.get("userId"), sub_type,
        )
        raise HTTPException(
            status_code=403,
            detail=(
                "This feature requires a Pro subscription. "
                f"Your current plan is: '{sub_type}'. "
                "Please upgrade at https://nithiai.lk/pricing"
            )
        )


def get_token_limits(payload: dict) -> dict:
    """
    Return the (max_input_tokens, max_output_tokens) for the caller's plan.
    These are read from config so they can be overridden via env vars.
    """
    from config import (
        MAX_FREE_INPUT_TOKEN,
        MAX_FREE_OUTPUT_TOKEN,
        MAX_PRO_INPUT_TOKEN,
        MAX_PRO_OUTPUT_TOKEN,
    )

    sub_type: str = payload.get("subscriptionType", "free")

    if sub_type in PRO_SUBSCRIPTION_TYPES:
        return {
            "max_input_tokens": MAX_PRO_INPUT_TOKEN,
            "max_output_tokens": MAX_PRO_OUTPUT_TOKEN,
        }

    return {
        "max_input_tokens": MAX_FREE_INPUT_TOKEN,
        "max_output_tokens": MAX_FREE_OUTPUT_TOKEN,
    }
