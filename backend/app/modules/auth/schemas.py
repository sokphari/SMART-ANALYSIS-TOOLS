from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


def is_strong_password(value: str) -> str:
    if len(value) < 12 or not any(c.islower() for c in value) or not any(c.isupper() for c in value) or not any(c.isdigit() for c in value) or not any(not c.isalnum() for c in value):
        raise ValueError("Password must include 12+ characters, upper/lowercase letters, a number, and a symbol")
    return value


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)

    @field_validator("password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return is_strong_password(value)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=12, max_length=128)

    @field_validator("new_password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return is_strong_password(value)


class UserOut(BaseModel):
    id: str
    name: str
    email: EmailStr
    roles: list[str]
    model_config = ConfigDict(from_attributes=True)


class ProfilePatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)


class SettingsPatch(BaseModel):
    timezone: str | None = Field(default=None, max_length=64)
    language: str | None = None
    theme: str | None = None
    default_symbol: str | None = Field(default=None, max_length=32)
    default_timeframe: str | None = Field(default=None, max_length=8)

    @model_validator(mode="after")
    def validate_values(self):
        if self.timezone is not None:
            from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
            try:
                ZoneInfo(self.timezone)
            except ZoneInfoNotFoundError:
                raise ValueError("timezone must be a valid IANA timezone") from None
        if self.language is not None and self.language not in {"en", "km"}:
            raise ValueError("language must be en or km")
        if self.theme is not None and self.theme not in {"dark", "light"}:
            raise ValueError("theme must be dark or light")
        return self
