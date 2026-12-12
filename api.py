"""Client for the AUX Home cloud API, ported from the Homey AUX Airco project."""
from __future__ import annotations

import base64
import json
import logging
import time
from typing import Any
from urllib.parse import urlencode

import aiohttp
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.asymmetric import padding as asym_padding
from cryptography.hazmat.primitives.serialization import load_der_public_key
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .const import (
    ACCOUNT_AES_KEY,
    AUX_HOST,
    AUX_USER_AGENT,
    STATIC_APP_TOKEN,
)

_LOGGER = logging.getLogger(__name__)


class AuxApiError(Exception):
    """AUX cloud API error."""

    def __init__(self, message: str, *, code: int | None = None, http_status: int | None = None, api_message: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.http_status = http_status
        self.api_message = api_message

    @property
    def session_expired(self) -> bool:
        detail = self.api_message.lower()
        return (
            self.http_status == 401
            or self.code == 401
            or ("token" in detail or "session" in detail)
            and any(word in detail for word in ("expired", "invalid", "unauthorized"))
            or "not logged in" in detail
        )


class AuxApi:
    def __init__(self, session: aiohttp.ClientSession, email: str, password: str, country: str) -> None:
        self._session = session
        self.email = email
        self.password = password
        self.country = country
        self.token: str | None = None
        self.uid: str | None = None
        self.nickname: str | None = None

    def _headers(self, bearer: str | None = None) -> dict[str, str]:
        return {
            "Accept": "*/*",
            "Accept-Language": "en-US",
            "aid": "1",
            "os": "2",
            "country": self.country,
            "User-Agent": AUX_USER_AGENT,
            "Authorization": f"bearer {bearer or STATIC_APP_TOKEN}",
        }

    async def _request(
        self,
        method: str,
        path: str,
        *,
        bearer: str | None = None,
        params: dict[str, str] | None = None,
        body: dict[str, Any] | None = None,
    ) -> Any:
        url = f"{AUX_HOST}{path}"
        headers = self._headers(bearer)
        try:
            async with self._session.request(
                method,
                url,
                headers=headers,
                params=params,
                json=body,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as response:
                raw = await response.text()
                try:
                    payload = json.loads(raw)
                except json.JSONDecodeError as err:
                    raise AuxApiError(
                        f"AUX returned a non-JSON response for {path} (HTTP {response.status})"
                    ) from err
                if response.status >= 400 or str(payload.get("code")) != "200":
                    try:
                        api_code = int(payload.get("code"))
                    except (TypeError, ValueError):
                        api_code = None
                    api_message = str(payload.get("message") or "")
                    raise AuxApiError(
                        f"AUX request {path} failed: HTTP {response.status}, "
                        f"code={payload.get('code')}, message={api_message}",
                        code=api_code,
                        http_status=response.status,
                        api_message=api_message,
                    )
                return payload.get("data")
        except (aiohttp.ClientError, TimeoutError) as err:
            raise AuxApiError(f"Unable to reach AUX cloud: {err}") from err

    @staticmethod
    def _encrypt_account(email: str) -> str:
        padder = padding.PKCS7(128).padder()
        padded = padder.update(email.encode("utf-8")) + padder.finalize()
        encryptor = Cipher(algorithms.AES(ACCOUNT_AES_KEY), modes.ECB()).encryptor()
        encrypted = encryptor.update(padded) + encryptor.finalize()
        return base64.b64encode(encrypted).decode("ascii")

    @staticmethod
    def _encrypt_password(public_key_der_b64: str, password: str) -> str:
        public_key_der = base64.b64decode(public_key_der_b64)
        public_key = load_der_public_key(public_key_der)
        raw = password.encode("utf-8")
        # The Homey implementation chunks at 117 bytes for a 1024-bit RSA key.
        encrypted_chunks: list[bytes] = []
        for offset in range(0, len(raw), 117):
            encrypted_chunks.append(
                public_key.encrypt(raw[offset : offset + 117], asym_padding.PKCS1v15())
            )
        return base64.b64encode(b"".join(encrypted_chunks)).decode("ascii")

    async def login(self) -> None:
        key_b64 = await self._request("GET", "/app/auth/getPubkey")
        account = self._encrypt_account(self.email)
        encrypted_password = self._encrypt_password(key_b64, self.password)
        data = await self._request(
            "POST",
            "/app/auth/login/pwd",
            body={
                "password": encrypted_password,
                "account": account,
                "ts": str(int(time.time() * 1000)),
                "publicKeyBase64": key_b64,
            },
        )
        try:
            self.token = data["token"]["token"]
            self.uid = data["appUser"]["uid"]
            self.nickname = data["appUser"].get("nickName")
        except (TypeError, KeyError) as err:
            raise AuxApiError("AUX login response did not contain a session token") from err

    async def async_list_devices(self) -> list[dict[str, Any]]:
        if not self.token:
            await self.login()
        try:
            result = await self._request(
                "GET", "/app/user_device", bearer=self.token, params={"getStatus": "1"}
            )
        except AuxApiError as err:
            if not err.session_expired:
                raise
            await self.login()
            result = await self._request(
                "GET", "/app/user_device", bearer=self.token, params={"getStatus": "1"}
            )
        return result or []

    async def async_send_control(self, device_id: str, intent: dict[str, int | float]) -> None:
        if not self.token:
            await self.login()
        try:
            await self._request(
                "POST",
                "/app/device/v2/control",
                bearer=self.token,
                body={"intent": intent, "dst": 1, "deviceId": device_id},
            )
        except AuxApiError as err:
            if not err.session_expired:
                raise
            await self.login()
            await self._request(
                "POST",
                "/app/device/v2/control",
                bearer=self.token,
                body={"intent": intent, "dst": 1, "deviceId": device_id},
            )


def parse_control_state(control_hex: str) -> dict[str, Any]:
    try:
        data = bytes.fromhex(control_hex)
        if len(data) <= 18:
            raise ValueError("control payload too short")
        half_degree = bool(data[12] & 0x80)
        return {
            "is_on": bool((data[18] >> 5) & 1),
            "hvac_mode": data[15] >> 5,
            "target_temperature": (data[10] >> 3) + 8 + (0.5 if half_degree else 0),
            "fan_speed_wire": data[13] >> 5,
        }
    except (ValueError, IndexError) as err:
        raise AuxApiError(f"Invalid AUX control status payload: {err}") from err


def parse_ambient_temperature(running_hex: str) -> float | None:
    try:
        data = bytes.fromhex(running_hex)
        if len(data) <= 15:
            return None
        return float(data[15] - 32)
    except (ValueError, IndexError):
        return None
