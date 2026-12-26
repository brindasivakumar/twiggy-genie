
import os

SECRET_KEY = os.getenv(
    "TWIGGY_SECRET_KEY",
    "twiggy-development-secret-change-before-production",
)

TOKEN_EXPIRE_MINUTES = 60 * 24
