from __future__ import annotations

from pathlib import Path

import yaml
from platformdirs import user_config_dir

from sshton.models import AppConfig


class ConfigStore:
    def __init__(self, app_name: str = "SSHTon") -> None:
        config_root = Path(user_config_dir(appname=app_name, appauthor=False))
        self._config_path = config_root / "config.yaml"

    @property
    def config_path(self) -> Path:
        return self._config_path

    def load(self) -> AppConfig:
        if not self._config_path.exists():
            return AppConfig()

        content = self._config_path.read_text(encoding="utf-8")
        loaded = yaml.safe_load(content)
        if loaded is None:
            return AppConfig()
        return AppConfig.model_validate(loaded)

    def save(self, config: AppConfig) -> None:
        self._config_path.parent.mkdir(parents=True, exist_ok=True)
        payload = config.model_dump(mode="json")
        serialized = yaml.safe_dump(payload, allow_unicode=False, sort_keys=False)
        self._config_path.write_text(serialized, encoding="utf-8")
