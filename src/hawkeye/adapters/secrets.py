from pathlib import Path
from typing import Any, cast

import dotenv

from hawkeye.config import get_settings

_ENV_FILE = Path.home() / ".hawkeye" / ".env"


class SecretsAdapter:
    """Loads platform credentials.

    Primary path: OS credential store (keyring, e.g. Windows Credential
    Manager from WSL2). Fallback path: ~/.hawkeye/.env with restricted
    permissions, outside the repo.
    """

    def __init__(self, env_file: Path = _ENV_FILE, keyring: Any | None = None) -> None:
        self._env_file = env_file
        self._keyring = keyring

    def get_secret(self, key: str) -> str | None:
        value = self._from_keyring(key)
        if value is not None:
            return value
        return self._from_env(key)

    def set_secret(self, key: str, value: str) -> None:
        if self._keyring is not None:
            try:
                self._keyring.set_password("hawkeye", key, value)
                return
            except Exception:
                pass
        self._write_env(key, value)

    def _from_keyring(self, key: str) -> str | None:
        if self._keyring is None:
            return None
        try:
            return cast(str | None, self._keyring.get_password("hawkeye", key))
        except Exception:
            return None

    def _from_env(self, key: str) -> str | None:
        if not self._env_file.exists():
            return None
        return dotenv.dotenv_values(self._env_file).get(key)

    def _write_env(self, key: str, value: str) -> None:
        existing = dotenv.dotenv_values(self._env_file) if self._env_file.exists() else {}
        existing[key] = value
        self._env_file.parent.mkdir(parents=True, exist_ok=True)
        content = "\n".join(f"{k}={v}" for k, v in existing.items()) + "\n"
        self._env_file.write_text(content)
        self._env_file.chmod(0o600)


def get_secret_adapter() -> SecretsAdapter:
    try:
        import keyring

        kr = keyring.get_keyring()
    except Exception:
        kr = None
    return SecretsAdapter(keyring=kr)


def get_secret(key: str) -> str | None:
    """Convenience for use inside the app without DI plumbing."""
    return get_secret_adapter().get_secret(key)
