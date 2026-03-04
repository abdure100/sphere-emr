"""FileMaker authentication service layer.

All FileMaker requests go through FMDataAPIClient — single gateway.
On login, the user's session token is stored in the client and used
for all subsequent Data API calls (scripts, records, claims, etc.).
"""

import json
import logging
from typing import Any

from filemaker_mcp.auth import data_api_client

logger = logging.getLogger(__name__)


async def store_user(user_data: dict[str, Any], layout: str) -> dict[str, Any]:
    """Create a user record in FileMaker.

    Args:
        user_data: Dict with firstName, lastName, email, password (hashed).
        layout: FileMaker layout for signup records.

    Returns:
        Dict with success status and userId.
    """
    try:
        result = await data_api_client.create_record(layout, user_data)
        record_id = result.get("response", {}).get("recordId", "")
        return {"success": True, "userId": record_id}
    except Exception as e:
        logger.error("Failed to store user: %s", e)
        return {"success": False, "error": str(e)}


async def validate_user(
    email: str, password: str, layout: str
) -> dict[str, Any]:
    """Validate user credentials via FMDataAPIClient.

    Logs in as the user through the shared Data API client. On success,
    the session token is stored in the client and used for all subsequent
    FileMaker requests (single active session).

    Args:
        email: FileMaker account name (email).
        password: FileMaker account password.
        layout: FileMaker layout (unused for session auth, kept for API compat).

    Returns:
        Dict with authenticated flag, token, and user info.
    """
    try:
        token = await data_api_client.login_as(email, password)
        logger.info("FM session login successful for %s", email)
        return {
            "authenticated": True,
            "token": token,
            "userName": email,
            "email": email,
        }
    except PermissionError:
        logger.info("FM login failed for %s: invalid credentials", email)
        return {"authenticated": False, "error": "Invalid credentials"}
    except ConnectionError:
        logger.error("Cannot connect to FileMaker Server")
        return {"authenticated": False, "error": "Cannot connect to FileMaker Server"}
    except Exception as e:
        logger.error("User validation error: %s", e)
        return {"authenticated": False, "error": str(e)}


async def execute_fm_script(
    script_name: str, script_params: dict[str, Any], layout: str
) -> dict[str, Any]:
    """Execute a FileMaker script.

    Args:
        script_name: Name of the FM script.
        script_params: Parameters to pass (serialized to JSON).
        layout: Layout context for the script.

    Returns:
        Dict with success status and script result.
    """
    try:
        param_str = json.dumps(script_params) if script_params else ""
        result = await data_api_client.execute_script(layout, script_name, param_str)
        return {
            "success": True,
            "message": "Script executed",
            "result": result.get("response", {}),
        }
    except Exception as e:
        logger.error("Script execution failed: %s", e)
        return {"success": False, "error": str(e)}


async def store_claim(claim_data: dict[str, Any], layout: str) -> dict[str, Any]:
    """Create a claim record in FileMaker.

    Args:
        claim_data: Claim fields (claim_id, user_email, claim_type, etc.).
        layout: FileMaker layout for claims.

    Returns:
        Dict with success status.
    """
    try:
        result = await data_api_client.create_record(layout, claim_data)
        return {"success": True, "recordId": result.get("response", {}).get("recordId", "")}
    except Exception as e:
        logger.error("Failed to store claim: %s", e)
        return {"success": False, "error": str(e)}
