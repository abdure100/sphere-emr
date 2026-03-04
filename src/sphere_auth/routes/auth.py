"""Authentication API routes.

Handles signup, login, token validation, and claim submission.
All FileMaker requests go through FMDataAPIClient — single gateway.
"""

import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from werkzeug.security import generate_password_hash

from filemaker_mcp.auth import data_api_client
from sphere_auth.config import auth_settings
from sphere_auth.services import fm_auth

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


class ClaimData(BaseModel):
    """Pydantic model for claim submission."""

    claim_id: str
    user_email: str
    claim_type: str
    claim_content: str
    timestamp: str = ""


@router.post("/signup")
async def signup(request: Request) -> JSONResponse:
    """Register a new user via FileMaker Data API."""
    data = await request.json()

    if not all(key in data for key in ["firstName", "lastName", "email", "password"]):
        raise HTTPException(status_code=400, detail="Missing required fields")

    hashed_password = generate_password_hash(data["password"])

    fm_data = {
        "firstName": data["firstName"],
        "lastName": data["lastName"],
        "email": data["email"],
        "password": hashed_password,
    }

    logger.info("Processing signup for user: %s", data["email"])

    result = await fm_auth.store_user(fm_data, auth_settings.fm_layout_signup)

    if not result.get("success"):
        logger.error("Failed to store user in FileMaker")
        raise HTTPException(status_code=500, detail="Failed to register user")

    return JSONResponse(
        content={
            "success": True,
            "message": "User registered successfully",
            "userId": result.get("userId", ""),
        },
        status_code=201,
    )


@router.post("/login")
async def login(request: Request) -> JSONResponse:
    """Authenticate a user via FileMaker Data API."""
    data = await request.json()

    if not all(key in data for key in ["email", "password"]):
        raise HTTPException(status_code=400, detail="Missing required fields")

    logger.info("Processing login for user: %s", data["email"])

    # Validate credentials against FileMaker
    validate_result = await fm_auth.validate_user(
        data["email"], data["password"], auth_settings.fm_layout_login
    )

    if not validate_result.get("authenticated"):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # Token comes directly from the FM session login
    token = validate_result.get("token", "")

    # Execute post-login FileMaker script (best-effort, don't block login)
    script_result = await fm_auth.execute_fm_script(
        "PostLoginScript",
        {"userEmail": data["email"]},
        auth_settings.fm_layout_login,
    )

    if script_result.get("success"):
        logger.info("Post-login script executed successfully")
    else:
        logger.warning("Post-login script failed: %s", script_result.get("error"))

    return JSONResponse(
        content={
            "success": True,
            "message": "Login successful",
            "token": token,
            "user": {
                "email": data["email"],
                "name": validate_result.get("userName", ""),
            },
        },
        status_code=200,
    )


@router.post("/validate")
async def validate(request: Request) -> JSONResponse:
    """Validate an authentication token against FileMaker.

    Checks if the submitted token matches the active session stored
    in FMDataAPIClient and verifies it's still valid with FileMaker.
    """
    data = await request.json()
    token = data.get("token")

    if not token:
        raise HTTPException(status_code=401, detail="Token required")

    # Check if this token matches the active session in the MCP client
    if data_api_client._token != token:
        return JSONResponse(
            content={"valid": False, "message": "Token does not match active session"},
            status_code=401,
        )

    # Verify the token is still valid by making a lightweight FM Data API call
    try:
        client = await data_api_client._get_client()
        response = await client.get(
            "/productInfo",
            headers=data_api_client._auth_header(token),
        )
        response.raise_for_status()
        return JSONResponse(
            content={"valid": True, "message": "Token is valid"},
            status_code=200,
        )
    except Exception:
        logger.warning("Token validation failed — session may have expired")
        return JSONResponse(
            content={"valid": False, "message": "Session expired"},
            status_code=401,
        )


@router.post("/send_claim")
async def send_claim(request: Request) -> JSONResponse:
    """Submit claim data to FileMaker."""
    data = await request.json()

    required = ["claim_id", "user_email", "claim_type", "claim_content"]
    if not all(key in data for key in required):
        raise HTTPException(status_code=400, detail="Missing required claim fields")

    logger.info("Processing claim %s for user %s", data["claim_id"], data["user_email"])

    claim_data = {
        "claim_id": data["claim_id"],
        "user_email": data["user_email"],
        "claim_type": data["claim_type"],
        "claim_content": data["claim_content"],
        "timestamp": data.get("timestamp", ""),
    }

    result = await fm_auth.store_claim(claim_data, auth_settings.fm_layout_claims)

    if not result.get("success"):
        raise HTTPException(status_code=500, detail="Failed to submit claim")

    return JSONResponse(
        content={
            "success": True,
            "message": "Claim submitted successfully",
            "claim_id": data["claim_id"],
        },
        status_code=201,
    )
