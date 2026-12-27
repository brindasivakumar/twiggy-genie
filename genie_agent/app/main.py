"""FastAPI entry point for the Genie Agent.

Exposes a single endpoint for the frontend to call the Genie Agent:
POST /chat — accepts a user message and Bearer token, returns a
structured response with assistant text and tool execution traces.
"""

import os
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from genie_agent.app.agent import process_user_message
from genie_agent.app.config import CONVERSATION_HISTORY_LIMIT
from genie_agent.app.guardrails import EXPLICIT_CONFIRMATION_PHRASES, MAX_MESSAGE_LENGTH, validate_message_text

# Create the FastAPI app
app = FastAPI(
    title="Twiggy Genie Agent",
    description="AI-powered restaurant ordering assistant",
    version="1.0.0",
)


# Read allowed origins from CORS_ORIGINS env var (comma-separated).
# Default to development origins if not set.
cors_origins_str = os.getenv(
    "CORS_ORIGINS",
    "http://127.0.0.1:5173,http://localhost:5173",
)
cors_origins = [origin.strip() for origin in cors_origins_str.split(",")]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


class ChatRequest(BaseModel):
    """Request body for the /chat endpoint."""
    message: str
    conversation_id: Optional[str] = None


class ChatResponse(BaseModel):
    """Response from the /chat endpoint."""
    assistant_text: str
    tool_traces: List[Dict[str, Any]]
    order_pending: bool
    total_amount: float = 0.0


@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(
    request: ChatRequest,
    authorization: str = Header(
        ...,
        description="Authorization header, e.g. 'Bearer <token>'",
    ),
    user_id: str | None = None,
    conversation_id: str = "default",
):
    """Process a user message through the Genie Agent.

    Parameters
    ----------
    message : str
        The user's raw message text.
    bearer_token : str
        The user's Bearer token for MCP authentication.
        Never exposed in prompts, logs, or responses beyond the MCP
        ``Authorization`` header.
    user_id : str, optional
        Explicit user identifier.  If omitted, a session-derived id
        is used.
    conversation_id : str, optional
        Conversation identifier.  Defaults to ``"default"``.

    Returns
    -------
    JSONResponse
        Structured response containing:
        - ``assistant_text``: The assistant's reply.
        - ``tool_traces``: List of tool execution records.
        - ``order_pending``: Whether an order preview is pending
          explicit user confirmation.
        - ``total_amount``: Order total from the latest preview.
    """
    # Extract Bearer token from Authorization header
    if not authorization or not authorization.strip():
        raise HTTPException(status_code=401, detail="Authorization header empty")

    parts = authorization.strip().split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=401, detail="Invalid authorization header format. Use 'Bearer <token>'"
        )
    bearer_token = parts[1]

    # Validate the message text.
    try:
        clean_message = validate_message_text(request.message, max_length=MAX_MESSAGE_LENGTH)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Process the message through the agent orchestration.
    result = await process_user_message(
        user_message=clean_message,
        bearer_token=bearer_token,
        user_id=user_id,
        conversation_id=(
            request.conversation_id
            if request.conversation_id is not None
            else conversation_id
        ),
    )

    # Return the structured response.
    return JSONResponse(
        content={
            "assistant_text": result["assistant_text"],
            "tool_traces": result["tool_traces"],
            "order_pending": result["order_pending"],
            "total_amount": result["total_amount"],
        }
    )


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "application": "Twiggy Genie Agent"}
