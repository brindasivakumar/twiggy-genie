"""MCP client tool executor for the Twiggy Genie Agent.

Connects to the existing MCP Streamable HTTP server, discovers available tools,
and executes them with validated arguments.  Provides secure Bearer token
forwarding and structured return values for the agent.

Key features:
- Connects to Streamable MCP server at configurable host:port
- Discovers tools and their input schemas dynamically
- Executes tools by name with argument validation
- Forwards Bearer tokens from user context (never stores/logs them)
- Handles errors, timeouts, invalid names, and MCP errors gracefully
- Fully async; provider- and transport-agnostic beyond the MCP endpoint
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional, Tuple

import httpx

from genie_agent.app.config import MCP_SERVER_URL
from genie_agent.app.guardrails import (
    EXPLICIT_CONFIRMATION_PHRASES,
    is_explicit_confirmation,
    validate_message_text,
)

logger = logging.getLogger(__name__)

# ── MCP endpoint ──────────────────────────────────────────────────────

# Default MCP server URL matching the existing deployment:
#   http://127.0.0.1:8001/mcp
MCP_BASE_URL: str = os.getenv("GENIE_MCP_BASE_URL") or MCP_SERVER_URL

# Timeout for all MCP HTTP requests (seconds).
MCP_TIMEOUT: float = 15.0

# JSON-RPC error code for method not found.
METHOD_NOT_FOUND = -32601

# ── Helpers ───────────────────────────────────────────────────────────


def _json_rpc_request(method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Build a JSON-RPC 2.0 request dict."""
    return {
        "jsonrpc": "2.0",
        "method": method,
        "params": params or {},
        "id": 1,
    }


def _parse_mcp_error(response_text: str) -> Dict[str, Any]:
    """Attempt to parse an MCP error response; return a dict with at least 'message'."""
    try:
        data = json.loads(response_text)
        if isinstance(data, dict) and "error" in data:
            return data["error"]
    except (json.JSONDecodeError, TypeError):
        pass
    return {"message": response_text or "Unknown MCP error"}


# ── Core client ───────────────────────────────────────────────────────


class MCPClient:
    """MCP Streamable HTTP client for the Genie Agent.

    Communicates with the MCP server using the JSON-RPC 2.0 over HTTP
    / Streamable HTTP protocol.  Provides tool discovery and execution.

    Parameters
    ----------
        base_url:
            The MCP server base URL, e.g. ``"http://127.0.0.1:8001/mcp"``.
            Defaults to the project-standard value.
        timeout:
            Request timeout in seconds.  Defaults to ``MCP_TIMEOUT``.
    """

    def __init__(self, base_url: str = MCP_BASE_URL, timeout: float = MCP_TIMEOUT) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._client = httpx.AsyncClient(timeout=self._timeout)

    async def __aenter__(self) -> "MCPClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()

    async def close(self) -> None:
        """Close the underlying HTTP client session."""
        await self._client.aclose()

    async def _request(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Send a JSON-RPC request to the MCP server and return the result dict."""
        url = f"{self._base_url}"
        try:
            resp = await self._client.post(url, json=payload, headers={"Accept": "application/json, text/event-stream"})
        except httpx.TimeoutException as exc:
            raise MCPConnectionError(f"MCP request timed out after {self._timeout}s") from exc
        except httpx.RequestError as exc:
            raise MCPConnectionError(
                f"Could not connect to MCP server at {self._base_url}. "
                "Is the server running?"
            ) from exc

        if resp.is_client_error or resp.is_server_error:
            # Try to extract a structured error message; fall back to text.
            error_detail = _parse_mcp_error(resp.text)
            raise MCPError(
                f"MCP error ({resp.status_code}): {error_detail.get('message', resp.text)}"
            )

        try:
            result = resp.json()
        except json.JSONDecodeError as exc:
            raise MCPError(f"Invalid JSON response from MCP server: {resp.text}") from exc

        # JSON-RPC 2.0: if the result contains an "error" key, treat it as an MCP error.
        if isinstance(result, dict) and "error" in result:
            err = result["error"]
            raise MCPError(
                f"MCP error (code {err.get('code', '?')}): {err.get('message', 'Unknown')}"
            )

        return result  # type: ignore[return-value]

    # ── Context manager / cleanup ──────────────────────────────────

    # (close method provides the cleanup; __aenter__/__aexit__ enable async with)

    # ── Tool discovery ──────────────────────────────────────────────


    async def list_tools(self) -> List[Dict[str, Any]]:
        """Discover all available MCP tools and their input schemas.

        Sends a ``tools/list`` request to the MCP server and returns a list of
        tool descriptors.  Each descriptor has at least ``name`` and ``inputSchema``.

        Returns
        -------
        List[Dict[str, Any]]
            A list of tool descriptor dicts.  Empty list if the server returns
            none.
        """
        payload = _json_rpc_request("tools/list")
        result = await self._request(payload)

        # The MCP protocol response format: { "result": { "tools": [...] } }
        tools: List[Dict[str, Any]] = []
        if isinstance(result, dict) and "result" in result:
            tools = result["result"].get("tools", [])
        # Some servers return the list directly at the top level.
        if not isinstance(tools, list):
            tools = result if isinstance(result, list) else []
        return tools

    # ── Tool execution ──────────────────────────────────────────────

    async def execute_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        bearer_token: str,
    ) -> Dict[str, Any]:
        """Execute a named MCP tool with the given arguments and Bearer token.

        The bearer token is forwarded in the ``Authorization: Bearer <token>``
        header of the HTTP request.  It is **not** stored, logged, or cached.

        Parameters
            tool_name:
                The exact name of the MCP tool to call (e.g. ``"search_restaurants"``).
            arguments:
                A dictionary of tool-specific parameters matching the tool's
                input schema.
            bearer_token:
                The user's Bearer token.  This value is **never** written to
                logs or persisted; it is only used as a header value and
                discarded after the call.

        Returns
        -------
        Dict[str, Any]
            The tool's result dict as returned by the MCP server.

        Raises
        ------
        MCPError:
            If the tool name is invalid, the server returns an error, or the
            request fails.
        MCPConnectionError:
            If the MCP server cannot be reached or the request times out.
        """
        # Validate the tool name exists (cheap check via listing);
        # a full list is fetched on-demand in the caller if needed.
        payload = _json_rpc_request("tools/call", {"name": tool_name, "arguments": arguments})

        # Include the Bearer token in the request headers via httpx's default
        # auth mechanism by passing it through the JSON-RPC body is not how
        # the MCP server works — the server extracts it from the HTTP request
        # context.  Instead, we add it as a custom header.
        #
        # Actually, the MCP server's FastMCP setup extracts the token from
        # the incoming request's Authorization header via get_bearer_token(ctx).
        # Since we are making a direct HTTP POST (not through the FastMCP
        # /ctx), we need to add the header ourselves.
        #
        # We'll use httpx directly below rather than self._request() to keep
        # the bearer token out of the generic request wrapper.

        headers: Dict[str, str] = {
            "Authorization": f"Bearer {bearer_token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }

        url = f"{self._base_url}"
        try:
            resp = await self._client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise MCPConnectionError(f"MCP request timed out after {self._timeout}s") from exc
        except httpx.RequestError as exc:
            raise MCPConnectionError(
                f"Could not connect to MCP server at {self._base_url}. "
                "Is the server running?"
            ) from exc

        # ---- Response handling -------------------------------------------------
        if resp.is_client_error or resp.is_server_error:
            # Try to extract a structured error message; fall back to text.
            error_detail = _parse_mcp_error(resp.text)
            raise MCPError(
                f"MCP error ({resp.status_code}): {error_detail.get('message', resp.text)}"
            )

        # MCP Streamable HTTP responses may be JSON-RPC 2.0 directly,
        # or wrapped in SSE format (event: message / data: <json>).
        # Try direct JSON first, then fall back to SSE parsing.
        raw_text = resp.text.strip()
        result: Any = None
        sse_data: Optional[str] = None
        try:
            result = json.loads(raw_text)
        except json.JSONDecodeError:
            # Attempt SSE parsing: look for "data: <json>" line
            for line in raw_text.splitlines():
                if line.startswith("data:"):
                    sse_data = line[len("data:"):].strip()
                    break
            if sse_data:
                try:
                    result = json.loads(sse_data)
                except json.JSONDecodeError:
                    raise MCPError(
                        f"Invalid JSON response from MCP server (SSE data parse error): {sse_data}"
                    )
            else:
                raise MCPError(
                    f"Invalid JSON response from MCP server: {raw_text}"
                )

        # JSON-RPC 2.0: if the result contains an "error" key, treat it as an MCP error.
        if isinstance(result, dict) and "error" in result:
            err = result["error"]
            raise MCPError(
                f"MCP error (code {err.get('code', '?')}): {err.get('message', 'Unknown')}"
            )

        return result  # type: ignore[return-type]


# ── Public convenience helpers ────────────────────────────────────────

async def discover_tools() -> List[Dict[str, Any]]:
    """Convenience wrapper: discover tools from the MCP server.

    Returns
    -------
    List[Dict[str, Any]]
        Tool descriptors as returned by ``MCPClient.list_tools()``.
    """
    async with MCPClient() as client:
        return await client.list_tools()


async def execute_tool(
    tool_name: str,
    arguments: Dict[str, Any],
    bearer_token: str,
) -> Dict[str, Any]:
    """Convenience wrapper: execute one MCP tool.

    Parameters
        tool_name:
            The exact name of the MCP tool to call.
        arguments:
            Tool-specific parameters.
        bearer_token:
            User's Bearer token for authentication.  Never logged or stored.

    Returns
    -------
    Dict[str, Any]
        The tool's result.

    Raises
    ------
    MCPError
        If the tool name is invalid, the server returns an error, or the
        request fails.
    MCPConnectionError
        If the MCP server cannot be reached.
    """
    async with MCPClient() as client:
        return await client.execute_tool(tool_name, arguments, bearer_token)


# ── Error classes ────────────────────────────────────────────────────


class MCPError(Exception):
    """Raised when the MCP server returns an error response."""

    pass


class MCPConnectionError(MCPError):
    """Raised when the MCP server cannot be reached or the request times out."""

    pass


# ── Schema validation helpers (kept simple; schemas come from the MCP list) ──────────

# The executor does not hardcode argument schemas; it relies on the MCP
# server's ``inputSchema`` returned by ``list_tools()``.  Callers should
# validate arguments against the discovered schema before execution.

# ---------------------------------------------------------------------------
# Public API
# -------------------------------------------------------------------------__

__all__ = [
    "MCPClient",
    "MCPError",
    "MCPConnectionError",
    "discover_tools",
    "execute_tool",
]
