from mcp.server.fastmcp import Context


def get_bearer_token(ctx: Context) -> str:
    """Extract the user's Bearer token from the incoming HTTP request."""

    try:
        request = ctx.request_context.request
    except (AttributeError, ValueError) as exc:
        raise ValueError(
            "HTTP request context is unavailable. Use Streamable HTTP transport."
        ) from exc

    if request is None:
        raise ValueError("HTTP request is required.")

    authorization = request.headers.get("authorization", "")
    scheme, separator, token = authorization.partition(" ")

    if not separator or scheme.lower() != "bearer" or not token.strip():
        raise ValueError(
            "Authentication required. Supply a valid Bearer token."
        )

    return token.strip()
