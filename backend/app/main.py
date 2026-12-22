from fastapi import FastAPI

app = FastAPI(title="Twiggy Genie API")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "application": "Twiggy Genie API"
    }
