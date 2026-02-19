from __future__ import annotations

import keyring


SERVICE = "mba_uploader_assist"

IDEOGRAM_KEY_USER = "ideogram_api_key"


def set_password(username: str, password: str) -> None:
    keyring.set_password(SERVICE, username, password)


def get_password(username: str) -> str | None:
    try:
        return keyring.get_password(SERVICE, username)
    except Exception:  # noqa: BLE001
        return None


def delete_password(username: str) -> None:
    try:
        keyring.delete_password(SERVICE, username)
    except Exception:  # noqa: BLE001
        pass


def set_ideogram_api_key(api_key: str) -> None:
    set_password(IDEOGRAM_KEY_USER, api_key)


def get_ideogram_api_key() -> str | None:
    return get_password(IDEOGRAM_KEY_USER)


def delete_ideogram_api_key() -> None:
    delete_password(IDEOGRAM_KEY_USER)
