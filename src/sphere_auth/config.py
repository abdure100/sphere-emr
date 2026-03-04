"""Configuration for the SphereEMR auth service.

Shares FM_HOST / FM_DATABASE / FM_USERNAME / FM_PASSWORD env vars
with filemaker_mcp, plus auth-specific settings.
"""

from pydantic_settings import BaseSettings


class AuthSettings(BaseSettings):
    """Auth service settings loaded from environment variables."""

    # Shared FileMaker credentials (same env vars as filemaker_mcp)
    fm_host: str = "localhost"
    fm_database: str = ""
    fm_username: str = "mcp_agent"
    fm_password: str = ""
    fm_verify_ssl: bool = True
    fm_timeout: int = 60

    # Auth-specific FileMaker layouts
    fm_layout_login: str = "mcp_login_layout"
    fm_layout_signup: str = "mcp_signup_layout"
    fm_layout_claims: str = "mcp_claims_layout"

    # Auth service runtime
    auth_host: str = "0.0.0.0"
    auth_port: int = 5002
    log_level: str = "INFO"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}

    @property
    def data_api_base_url(self) -> str:
        """Base URL for FileMaker Data API."""
        return f"https://{self.fm_host}/fmi/data/vLatest/databases/{self.fm_database}"


auth_settings = AuthSettings()
