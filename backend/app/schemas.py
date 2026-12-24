from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=6, max_length=72)
    display_name: str = Field(default="", max_length=40)

    @field_validator("username")
    @classmethod
    def clean_username(cls, value: str) -> str:
        value = value.strip().lower()
        if not all(("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in {"_", "-", "."} for ch in value):
            raise ValueError("账号仅支持英文字母、数字、下划线、短横线和点")
        return value


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=72)


class ConditionIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    filters: dict[str, Any] = Field(default_factory=dict)


class ScheduleIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    condition_id: int
    enabled: bool = False
    interval_minutes: int = Field(default=120, ge=15, le=10080)


class ScheduleUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    enabled: bool | None = None
    interval_minutes: int | None = Field(default=None, ge=15, le=10080)


class SettingsIn(BaseModel):
    min_delay_seconds: float = Field(ge=5, le=60)
    max_delay_seconds: float = Field(ge=5, le=120)
    download_video: bool = True
    download_cover: bool = True
    top_n: int = Field(default=10, ge=1, le=10)

    @field_validator("max_delay_seconds")
    @classmethod
    def delay_order(cls, value: float, info):
        minimum = info.data.get("min_delay_seconds", 5)
        if value < minimum:
            raise ValueError("最大等待时间不能小于最小等待时间")
        return value


class VideoIdsIn(BaseModel):
    ids: list[int] = Field(default_factory=list, max_length=500)


class DeleteVideoIn(BaseModel):
    reason: str = Field(default="", max_length=500)


class ScheduleRunIn(BaseModel):
    pass
