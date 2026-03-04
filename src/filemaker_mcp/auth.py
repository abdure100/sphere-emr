"""FileMaker API authentication management.

Supports two auth patterns:
- OData v4: Basic auth (stateless, used for read queries)
- Data API: Session tokens (stateful, needed for CRUD and scripts)
"""

import logging
import urllib.parse
from typing import TYPE_CHECKING, Any

import httpx

from filemaker_mcp.config import settings

if TYPE_CHECKING:
    from filemaker_mcp.config import TenantConfig

logger = logging.getLogger(__name__)


class FMODataClient:
    """Async HTTP client for FileMaker OData v4 API.

    Uses Basic auth. Stateless — no session management needed.
    Handles common error patterns from FM Server.
    """

    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the async HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=settings.odata_base_url,
                auth=settings.basic_auth,
                verify=settings.fm_verify_ssl,
                timeout=settings.fm_timeout,
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                },
            )
        return self._client

    def _handle_request_error(
        self, e: Exception, path: str, *, not_found_hint: str = "table name"
    ) -> None:
        """Handle common FM OData request errors.

        Args:
            e: The caught exception (ConnectError or HTTPStatusError).
            path: The request path, for error messages.
            not_found_hint: What to tell the user to verify on 404
                (e.g. "table name" or "record key").

        Raises:
            ConnectionError: When FM Server is unreachable.
            PermissionError: On 401 authentication failure.
            ValueError: On 404 or other HTTP errors.
        """
        if isinstance(e, httpx.ConnectError):
            logger.error("Cannot connect to FM Server at %s: %s", settings.fm_host, e)
            raise ConnectionError(
                f"Cannot connect to FileMaker Server at {settings.fm_host}. "
                "Verify the server is running and accessible."
            ) from e

        if isinstance(e, httpx.HTTPStatusError):
            status = e.response.status_code
            if status == 401:
                logger.error("Authentication failed for user %s", settings.fm_username)
                raise PermissionError(
                    f"Authentication failed for FM user '{settings.fm_username}'. "
                    "Check credentials and extended privileges (fmodata)."
                ) from e
            if status == 404:
                logger.error("Resource not found: %s", path)
                raise ValueError(
                    f"Resource not found: '{path}'. "
                    f"Verify the {not_found_hint} and that it's exposed via OData."
                ) from e
            # Other HTTP errors — try to extract FM's error message
            fm_error_msg = ""
            try:
                error_data = e.response.json()
                if isinstance(error_data, dict) and "error" in error_data:
                    error_obj = error_data["error"]
                    if isinstance(error_obj, dict) and "message" in error_obj:
                        fm_error_msg = str(error_obj["message"])
            except Exception:
                fm_error_msg = e.response.text[:500]

            logger.error("FM OData error %d: %s", status, fm_error_msg or e.response.text)
            raise ValueError(
                f"FileMaker OData error ({status}): {fm_error_msg or f'Status {status}'}"
            ) from e

        raise  # Re-raise unexpected exception types

    async def get(self, path: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        """Make a GET request to the OData API.

        Args:
            path: Relative path (e.g., "Location" or "$metadata")
            params: OData query parameters ($filter, $select, $top, etc.)

        Returns:
            Parsed JSON response

        Raises:
            httpx.HTTPStatusError: On 4xx/5xx responses
            ConnectionError: When FM Server is unreachable
        """
        client = await self._get_client()
        try:
            request_timeout = 120.0 if path == "$metadata" else None
            # FM OData rejects '+' for spaces — must use %20. Also needs
            # literal $ (param keys) and , ($select lists) preserved.
            url = f"/{path}"
            if params:
                qs = urllib.parse.urlencode(
                    params,
                    quote_via=lambda s, safe="", encoding=None, errors=None: urllib.parse.quote(
                        s, safe="$,/'"
                    ),
                )
                url = f"{url}?{qs}"
            # $metadata must request XML — FM returns CSDL JSON with Accept: application/json
            headers = {"Accept": "application/xml"} if path == "$metadata" else None
            response = await client.get(url, timeout=request_timeout, headers=headers)
            response.raise_for_status()

            # $metadata returns XML, everything else returns JSON
            if path == "$metadata":
                return {"metadata_xml": response.text}

            return response.json()  # type: ignore[no-any-return]

        except (httpx.ConnectError, httpx.HTTPStatusError) as e:
            self._handle_request_error(e, path)

    async def post(self, path: str, json_body: dict[str, Any] | None = None) -> dict[str, Any]:
        """Make a POST request to the OData API.

        Used for OData action invocation (e.g., Script.{name}).

        Args:
            path: Relative path (e.g., "Script.RefreshDDL")
            json_body: JSON body to send with the request

        Returns:
            Parsed JSON response

        Raises:
            PermissionError: On 401 authentication failure
            ValueError: On 404 or other HTTP errors
            ConnectionError: When FM Server is unreachable
        """
        client = await self._get_client()
        try:
            response = await client.post(f"/{path}", json=json_body)
            response.raise_for_status()
            return response.json()  # type: ignore[no-any-return]

        except (httpx.ConnectError, httpx.HTTPStatusError) as e:
            self._handle_request_error(e, path)

    async def patch(self, path: str, json_body: dict[str, Any] | None = None) -> dict[str, Any]:
        """Make a PATCH request to the OData API.

        Used for updating existing OData records (e.g., TBL_DDL_Context('key')).

        Args:
            path: Relative path with key, e.g. "TBL_DDL_Context('123')".
            json_body: Fields to update.

        Returns:
            Parsed JSON response (may be empty dict for 204 No Content).

        Raises:
            PermissionError: On 401 authentication failure.
            ValueError: On 404 or other HTTP errors.
            ConnectionError: When FM Server is unreachable.
        """
        client = await self._get_client()
        try:
            response = await client.patch(f"/{path}", json=json_body)
            response.raise_for_status()
            if response.status_code == 204:
                return {}
            return response.json()  # type: ignore[no-any-return]

        except (httpx.ConnectError, httpx.HTTPStatusError) as e:
            self._handle_request_error(e, path)

    async def delete(self, path: str) -> dict[str, Any]:
        """Make a DELETE request to the OData API.

        Used for removing OData records (e.g., TBL_DDL_Context('key')).

        Args:
            path: Relative path with key, e.g. "TBL_DDL_Context('123')".

        Returns:
            Empty dict (DELETE typically returns 204 No Content).

        Raises:
            PermissionError: On 401 authentication failure.
            ValueError: On 404 or other HTTP errors.
            ConnectionError: When FM Server is unreachable.
        """
        client = await self._get_client()
        try:
            response = await client.delete(f"/{path}")
            response.raise_for_status()
            if response.status_code == 204:
                return {}
            return response.json()  # type: ignore[no-any-return]

        except (httpx.ConnectError, httpx.HTTPStatusError) as e:
            self._handle_request_error(e, path, not_found_hint="record key")

    async def close(self) -> None:
        """Close the HTTP client connection."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            logger.debug("OData client connection closed")


class FMDataAPIClient:
    """Async HTTP client for FileMaker Data API.

    Uses session-based auth (login → token → use → logout).
    Used for CRUD operations and script execution.
    """

    def __init__(self) -> None:
        self._token: str | None = None
        self._client: httpx.AsyncClient | None = None
        self._credentials: tuple[str, str] | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the async HTTP client (no auth header — token added per-request)."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=settings.data_api_base_url,
                verify=settings.fm_verify_ssl,
                timeout=settings.fm_timeout,
                headers={
                    "Content-Type": "application/json",
                },
            )
        return self._client

    async def _ensure_token(self) -> str:
        """Return a valid session token, logging in if needed.

        Uses stored user credentials if available, otherwise falls back
        to system credentials from config.
        """
        if self._token is None:
            if self._credentials:
                await self.login_as(*self._credentials)
            else:
                await self.login()
        return self._token

    def _auth_header(self, token: str) -> dict[str, str]:
        """Build Authorization header for Data API requests."""
        return {"Authorization": f"Bearer {token}"}

    async def login(self) -> str:
        """Authenticate with FileMaker Data API and get a session token.

        Returns:
            Session token string.
        """
        client = await self._get_client()
        try:
            response = await client.post(
                "/sessions",
                headers={"Content-Length": "0"},
                auth=(settings.fm_username, settings.fm_password),
            )
            response.raise_for_status()
            data = response.json()
            token = data["response"]["token"]
            self._token = token
            logger.info("Data API session established")
            return token
        except httpx.HTTPStatusError as e:
            logger.error("Data API login failed: %s", e.response.status_code)
            raise PermissionError(
                f"Data API login failed for user '{settings.fm_username}'. "
                "Check credentials and fmrest extended privilege."
            ) from e
        except httpx.ConnectError as e:
            raise ConnectionError(
                f"Cannot connect to FileMaker Server at {settings.fm_host}."
            ) from e

    async def login_as(self, email: str, password: str) -> str:
        """Authenticate as a specific user and store the session token.

        Releases any existing session first, then logs in with the provided
        credentials. The token is stored for all subsequent Data API calls.

        Args:
            email: FileMaker account name.
            password: FileMaker account password.

        Returns:
            Session token string.
        """
        await self.logout()
        self._credentials = (email, password)
        client = await self._get_client()
        try:
            response = await client.post(
                "/sessions",
                headers={"Content-Length": "0"},
                auth=(email, password),
            )
            response.raise_for_status()
            data = response.json()
            token = data["response"]["token"]
            self._token = token
            logger.info("Data API session established for user %s", email)
            return token
        except httpx.HTTPStatusError as e:
            self._credentials = None
            status = e.response.status_code
            if status == 401:
                logger.info("Data API login failed for %s: invalid credentials", email)
                raise PermissionError(
                    f"Invalid credentials for user '{email}'."
                ) from e
            logger.error("Data API login error %d for %s", status, email)
            raise PermissionError(
                f"Data API login failed ({status}) for user '{email}'."
            ) from e
        except httpx.ConnectError as e:
            self._credentials = None
            raise ConnectionError(
                f"Cannot connect to FileMaker Server at {settings.fm_host}."
            ) from e

    async def logout(self) -> None:
        """Release the session token."""
        if self._token and self._client and not self._client.is_closed:
            try:
                await self._client.delete(
                    f"/sessions/{self._token}",
                    headers=self._auth_header(self._token),
                )
                logger.info("Data API session released")
            except Exception:
                logger.warning("Failed to release Data API session token")
            finally:
                self._token = None

    async def _request_with_retry(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Make an authenticated Data API request, retrying once on 401."""
        client = await self._get_client()
        token = await self._ensure_token()

        for attempt in range(2):
            try:
                response = await client.request(
                    method,
                    path,
                    json=json_body,
                    headers=self._auth_header(token),
                )
                response.raise_for_status()
                if response.status_code == 200:
                    return response.json()  # type: ignore[no-any-return]
                return {}
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 401 and attempt == 0:
                    logger.info("Data API token expired, re-authenticating")
                    self._token = None
                    token = await self._ensure_token()
                    continue
                raise ValueError(
                    f"Data API error ({e.response.status_code}): {e.response.text[:500]}"
                ) from e
            except httpx.ConnectError as e:
                raise ConnectionError(
                    f"Cannot connect to FileMaker Server at {settings.fm_host}."
                ) from e
        return {}  # unreachable but satisfies type checker

    async def create_record(
        self, layout: str, field_data: dict[str, Any]
    ) -> dict[str, Any]:
        """Create a record on the specified layout.

        Args:
            layout: FileMaker layout name.
            field_data: Field name → value mapping.

        Returns:
            Data API response with recordId.
        """
        return await self._request_with_retry(
            "POST",
            f"/layouts/{layout}/records",
            json_body={"fieldData": field_data},
        )

    async def find_records(
        self, layout: str, query: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Perform a find on the specified layout.

        Args:
            layout: FileMaker layout name.
            query: List of find request dicts, e.g. [{"email": "user@example.com"}].

        Returns:
            Data API response with matching records.
        """
        return await self._request_with_retry(
            "POST",
            f"/layouts/{layout}/_find",
            json_body={"query": query},
        )

    async def execute_script(
        self, layout: str, script_name: str, script_param: str = ""
    ) -> dict[str, Any]:
        """Execute a FileMaker script.

        Args:
            layout: Layout context for the script.
            script_name: Name of the FM script to run.
            script_param: Optional script parameter (string).

        Returns:
            Data API response with script result.
        """
        client = await self._get_client()
        token = await self._ensure_token()
        path = f"/layouts/{layout}/script/{script_name}"
        if script_param:
            path += f"?script.param={urllib.parse.quote(script_param)}"
        try:
            response = await client.get(path, headers=self._auth_header(token))
            response.raise_for_status()
            return response.json()  # type: ignore[no-any-return]
        except httpx.HTTPStatusError as e:
            raise ValueError(
                f"Script execution failed ({e.response.status_code}): "
                f"{e.response.text[:500]}"
            ) from e

    async def close(self) -> None:
        """Logout and close the HTTP client."""
        await self.logout()
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            logger.debug("Data API client connection closed")


# Singleton clients
odata_client = FMODataClient()
data_api_client = FMDataAPIClient()


async def reset_client(tenant: "TenantConfig") -> None:
    """Close the current OData client and recreate with new tenant credentials.

    Args:
        tenant: New tenant configuration to connect to.
    """
    await odata_client.close()
    odata_client._client = httpx.AsyncClient(
        base_url=f"https://{tenant.host}/fmi/odata/v4/{tenant.database}",
        auth=(tenant.username, tenant.password),
        verify=tenant.verify_ssl,
        timeout=tenant.timeout,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
