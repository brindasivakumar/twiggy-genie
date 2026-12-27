import httpx

from app.config import BACKEND_API_URL, HTTP_TIMEOUT_SECONDS


class BackendAPIError(Exception):
    """Raised when the Twiggy backend returns an error."""


class BackendClient:
    """HTTP client for communicating with the Twiggy backend."""

    def __init__(self, access_token: str | None = None):
        self.access_token = access_token

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict | None = None,
        json: dict | None = None,
        authenticated: bool = False,
    ):
        headers = {}

        if authenticated:
            if not self.access_token:
                raise BackendAPIError(
                    "Authentication required. No user access token supplied."
                )

            headers["Authorization"] = f"Bearer {self.access_token}"

        headers["Accept"] = "application/json, text/event-stream"

        url = f"{BACKEND_API_URL}{path}"

        try:
            async with httpx.AsyncClient(
                timeout=HTTP_TIMEOUT_SECONDS
            ) as client:
                response = await client.request(
                    method=method,
                    url=url,
                    params=params,
                    json=json,
                    headers=headers,
                )

            if response.is_error:
                try:
                    error_data = response.json()
                    detail = error_data.get("detail", response.text)
                except ValueError:
                    detail = response.text

                raise BackendAPIError(
                    f"Backend error ({response.status_code}): {detail}"
                )

            if response.status_code == 204 or not response.content:
                return None

            return response.json()

        except httpx.TimeoutException as exc:
            raise BackendAPIError(
                "Twiggy backend request timed out."
            ) from exc

        except httpx.RequestError as exc:
            raise BackendAPIError(
                "Could not connect to the Twiggy backend. "
                "Check whether the backend is running."
            ) from exc

    async def get(
        self,
        path: str,
        *,
        params: dict | None = None,
        authenticated: bool = False,
    ):
        return await self.request(
            "GET",
            path,
            params=params,
            authenticated=authenticated,
        )

    async def post(
        self,
        path: str,
        *,
        json: dict | None = None,
        authenticated: bool = False,
    ):
        return await self.request(
            "POST",
            path,
            json=json,
            authenticated=authenticated,
        )

    async def put(
        self,
        path: str,
        *,
        json: dict | None = None,
        authenticated: bool = False,
    ):
        return await self.request(
            "PUT",
            path,
            json=json,
            authenticated=authenticated,
        )

    async def delete(
        self,
        path: str,
        *,
        authenticated: bool = False,
    ):
        return await self.request(
            "DELETE",
            path,
            authenticated=authenticated,
        )

    @classmethod
    def with_token(cls, access_token: str):
        """Create a BackendClient pre-supplied with the given access token.

        Used by the MCP server layer to inject the user's Bearer token
        extracted from the MCP request context.
        """
        instance = cls()
        instance.access_token = access_token
        return instance
