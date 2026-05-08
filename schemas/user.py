from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserUpdateSafe(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = None

    model_config = ConfigDict(extra="forbid")
