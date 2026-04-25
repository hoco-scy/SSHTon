from __future__ import annotations

import keyring

SERVICE_NAME = "sshton"


def save_password(profile_name: str, username: str, password: str) -> None:
    key = f"{profile_name}:{username}"
    keyring.set_password(SERVICE_NAME, key, password)


def load_password(profile_name: str, username: str) -> str | None:
    key = f"{profile_name}:{username}"
    return keyring.get_password(SERVICE_NAME, key)
