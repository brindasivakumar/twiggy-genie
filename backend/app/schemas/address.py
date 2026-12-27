from pydantic import BaseModel, ConfigDict, Field, field_validator


class DefaultAddressUpdate(BaseModel):
    address: str = Field(min_length=1)
    city: str = Field(min_length=1, max_length=100)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)

    model_config = ConfigDict(extra="forbid")

    @field_validator("address", "city")
    @classmethod
    def trim_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value


class DefaultAddressResponse(BaseModel):
    id: int
    address: str
    city: str
    latitude: float
    longitude: float
    is_default: bool

    model_config = ConfigDict(from_attributes=True)
