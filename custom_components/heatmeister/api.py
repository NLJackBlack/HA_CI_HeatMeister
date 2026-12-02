"""Local HTTP API client with Digest auth for legacy and current firmware."""
from __future__ import annotations
import asyncio
import hashlib
import secrets
from typing import Any
from urllib.parse import urlencode
import aiohttp
from .compat import normalize_status

class HeatMeisterApiError(Exception):
    """Base API error."""

class HeatMeisterAuthenticationRequired(HeatMeisterApiError):
    """HTTP Digest authentication is required."""

class HeatMeisterInvalidAuthentication(HeatMeisterApiError):
    """Credentials were rejected."""

class HeatMeisterApi:
    def __init__(self, host: str, session: aiohttp.ClientSession, username: str | None = None, password: str | None = None):
        self.host = host.strip().removeprefix("http://").removeprefix("https://").rstrip("/")
        self._session = session
        self.username = username or None
        self.password = password if self.username else None
        self._digest_challenge: dict[str, str] | None = None
        self._nonce_count = 0

    @property
    def base_url(self):
        return f"http://{self.host}"

    @staticmethod
    def _parse_digest_challenge(header):
        if not header or not header.lower().startswith("digest "):
            return None
        parts, current, quoted = [], "", False
        for char in header[7:]:
            if char == '"':
                quoted = not quoted
            if char == "," and not quoted:
                parts.append(current.strip()); current = ""
            else:
                current += char
        if current.strip(): parts.append(current.strip())
        result = {}
        for part in parts:
            if "=" in part:
                key, value = part.split("=", 1)
                result[key.strip().lower()] = value.strip().strip('"')
        return result if "realm" in result and "nonce" in result else None

    @staticmethod
    def _hash(value: str, algorithm: str) -> str:
        algorithm = algorithm.upper().replace("-SESS", "")
        if algorithm == "MD5": return hashlib.md5(value.encode()).hexdigest()
        if algorithm == "SHA-256": return hashlib.sha256(value.encode()).hexdigest()
        raise HeatMeisterApiError(f"Unsupported Digest algorithm: {algorithm}")

    def _build_digest_authorization(self, method, uri, challenge):
        if not self.username:
            raise HeatMeisterAuthenticationRequired("Credentials required")
        realm, nonce = challenge["realm"], challenge["nonce"]
        algorithm = challenge.get("algorithm", "MD5")
        available_qops = [s.strip().lower() for s in challenge.get("qop", "").split(",")]
        if challenge.get("qop") and "auth" not in available_qops:
            raise HeatMeisterApiError("Unsupported Digest qop")
        qop = "auth" if "auth" in available_qops else None
        self._nonce_count += 1
        nc, cnonce = f"{self._nonce_count:08x}", secrets.token_hex(8)
        ha1 = self._hash(f"{self.username}:{realm}:{self.password or ''}", algorithm)
        if algorithm.upper().endswith("-SESS"):
            ha1 = self._hash(f"{ha1}:{nonce}:{cnonce}", algorithm)
        ha2 = self._hash(f"{method}:{uri}", algorithm)
        digest = self._hash(f"{ha1}:{nonce}:{nc}:{cnonce}:{qop}:{ha2}" if qop else f"{ha1}:{nonce}:{ha2}", algorithm)
        fields = [f'username="{self.username}"', f'realm="{realm}"', f'nonce="{nonce}"', f'uri="{uri}"', f'response="{digest}"']
        if "algorithm" in challenge: fields.append(f"algorithm={algorithm}")
        if "opaque" in challenge: fields.append(f'opaque="{challenge["opaque"]}"')
        if qop: fields += ["qop=auth", f"nc={nc}", f'cnonce="{cnonce}"']
        return "Digest " + ", ".join(fields)

    async def _async_request(self, path: str, params: dict[str, str] | None = None, expect_json=False):
        query = urlencode(params or {})
        uri = path + (f"?{query}" if query else "")
        url = f"{self.base_url}{uri}"
        async def send(header=None):
            return await self._session.get(url, headers={"Authorization": header} if header else None)
        try:
            async with asyncio.timeout(5):
                header = self._build_digest_authorization("GET", uri, self._digest_challenge) if self.username and self._digest_challenge else None
                response = await send(header)
                if response.status == 401:
                    challenge = self._parse_digest_challenge(response.headers.get("WWW-Authenticate"))
                    response.release()
                    if challenge is None: raise HeatMeisterApiError("Unsupported authentication")
                    self._digest_challenge = challenge
                    self._nonce_count = 0
                    if not self.username: raise HeatMeisterAuthenticationRequired("Digest authentication required")
                    response = await send(self._build_digest_authorization("GET", uri, challenge))
                    if response.status == 401:
                        response.release()
                        raise HeatMeisterInvalidAuthentication("Invalid HeatMeister credentials")
                response.raise_for_status()
                if expect_json:
                    payload = await response.json(content_type=None)
                    response.release()
                    return payload
                result = (await response.text()).strip()
                response.release()
                # Since firmware v2.8.3 setStatus acknowledges success/failure.
                if path == "/setStatus" and result.lower().startswith(("error", "fail")):
                    raise HeatMeisterApiError(f"HeatMeister rejected parameter change: {result[:160]}")
                return None
        except (HeatMeisterApiError, HeatMeisterAuthenticationRequired, HeatMeisterInvalidAuthentication):
            raise
        except (TimeoutError, aiohttp.ClientError, ValueError) as err:
            raise HeatMeisterApiError(f"Could not communicate with HeatMeister at {self.host}") from err

    async def async_get_status(self) -> dict[str, Any]:
        data = await self._async_request("/getStatus", expect_json=True)
        if not isinstance(data, dict):
            raise HeatMeisterApiError("Unexpected HeatMeister status response")
        if not any(data.get(k) is not None for k in ("NODE_NAME", "WIFI_HOSTNAME", "FW_VERSION")):
            raise HeatMeisterApiError("Response does not look like a HeatMeister")
        return normalize_status(data)

    async def async_set_status(self, **params):
        await self._async_request("/setStatus", params={key: str(value) for key, value in params.items()})
