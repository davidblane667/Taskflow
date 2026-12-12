from pydantic import BaseModel, ConfigDict, Field, field_validator


class Token(BaseModel):
    access_token: str
    token_type: str = Field(default="bearer")


class UserIn(BaseModel):
    name: str = Field(min_length=2)
    password: str = Field(min_length=8)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str = Field(min_length=2)


class UserStats(BaseModel):
    name: str
    total: int
    open: int


class TaskIn(BaseModel):
    title: str = Field(min_length=3)
    priority: int = Field(default=3, ge=1, le=5)
    description: str | None = Field(default=None)


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=3)
    priority: int | None = Field(default=None, ge=1, le=5)
    done: bool | None = Field(default=None)
    description: str | None = Field(default=None)

    @field_validator("title", "priority", "done")
    @classmethod
    def validate_null(cls, v: int | str | bool | None) -> int | str | bool:
        if v is None:
            raise ValueError("value cannot be null")
        return v


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    priority: int
    done: bool
    description: str | None
    user_id: int
