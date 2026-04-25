from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class AuthMode(StrEnum):
    PASSWORD = "password"
    KEY = "key"


class TunnelProfile(BaseModel):
    name: str = Field(default="default")
    host: str = Field(default="127.0.0.1")
    ssh_port: int = Field(default=22, ge=1, le=65535)
    username: str = Field(default="root")
    auth_mode: AuthMode = Field(default=AuthMode.PASSWORD)
    key_path: str | None = Field(default=None)
    local_bind_host: str = Field(default="127.0.0.1")
    local_bind_port: int = Field(default=1080, ge=1, le=65535)
    remote_host: str = Field(default="127.0.0.1")
    remote_port: int = Field(default=1080, ge=1, le=65535)
    auto_reconnect: bool = Field(default=True)


class AppConfig(BaseModel):
    selected_profile: str = Field(default="default")
    profiles: list[TunnelProfile] = Field(default_factory=lambda: [TunnelProfile()])

    def get_selected_profile(self) -> TunnelProfile:
        for profile in self.profiles:
            if profile.name == self.selected_profile:
                return profile
        fallback = self.profiles[0]
        self.selected_profile = fallback.name
        return fallback
