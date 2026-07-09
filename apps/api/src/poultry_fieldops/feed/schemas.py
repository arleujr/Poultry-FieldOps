from pydantic import BaseModel, ConfigDict, Field


class FeedTypeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=120)
    code: str = Field(min_length=2, max_length=40, pattern="^[A-Z0-9_-]+$")
