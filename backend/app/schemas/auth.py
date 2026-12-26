
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SignupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8)
    diet: str = "nonveg"
    allergens: list[str] = []
    default_budget: int = Field(default=500, ge=1)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class EvalTokenRequest(BaseModel):
    diet: str
    allergens: list[str] = []
    city: str
    budget: int = Field(default=500, ge=1)
