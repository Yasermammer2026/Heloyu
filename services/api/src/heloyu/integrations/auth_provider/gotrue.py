"""Client for self-hosted Supabase Auth (GoTrue v2.200.0). See docs/decisions/0001-auth-gotrue-bff.md.

Only the Heloyu API talks to GoTrue. Admin calls carry a 60-second service_role token signed with a
verify-only key that GoTrue trusts by `kid`; user calls carry the user's own access token.
"""

import base64
import time
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from typing import Any, Literal

import httpx
import jwt

from heloyu.core.config import Settings, get_settings

LinkType = Literal["signup", "recovery"]
VerifyType = Literal["signup", "recovery"]


class AuthProviderError(Exception):
    """GoTrue refused a request. `code` is GoTrue's error_code (e.g. invalid_credentials)."""

    def __init__(self, status: int, code: str, message: str = "") -> None:
        super().__init__(f"{status} {code} {message}".strip())
        self.status = status
        self.code = code


class AuthProviderUnavailableError(Exception):
    """GoTrue could not be reached or answered with a server error."""


@dataclass(frozen=True)
class ProviderUser:
    id: str
    email: str | None
    email_confirmed: bool
    providers: tuple[str, ...]
    created_at: datetime | None = None
    banned: bool = False

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "ProviderUser":
        identities = data.get("identities") or []
        created = data.get("created_at")
        return cls(
            id=str(data["id"]),
            email=data.get("email") or None,
            email_confirmed=bool(data.get("email_confirmed_at")),
            providers=tuple(sorted({str(i.get("provider")) for i in identities if i.get("provider")})),
            created_at=datetime.fromisoformat(created.replace("Z", "+00:00")) if created else None,
            banned=bool(data.get("banned_until")),
        )


@dataclass(frozen=True)
class ProviderSession:
    access_token: str
    refresh_token: str
    expires_in: int
    user: ProviderUser

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "ProviderSession":
        return cls(
            access_token=str(data["access_token"]),
            refresh_token=str(data["refresh_token"]),
            expires_in=int(data.get("expires_in", 900)),
            user=ProviderUser.from_json(data["user"]),
        )


def _svg_data_uri(svg: str) -> str:
    """GoTrue returns the QR code as SVG markup; a data URI can go straight into an <img> (no inline SVG)."""
    if not svg or svg.startswith("data:"):
        return svg
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


@dataclass(frozen=True)
class Factor:
    id: str
    factor_type: str
    status: str  # unverified | verified

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Factor":
        return cls(
            id=str(data["id"]), factor_type=str(data.get("factor_type")), status=str(data.get("status"))
        )


@dataclass(frozen=True)
class TotpEnrolment:
    factor_id: str
    secret: str
    uri: str
    qr_code: str  # an SVG data URI from GoTrue


@dataclass(frozen=True)
class GeneratedLink:
    user: ProviderUser
    hashed_token: str
    email_otp: str


@dataclass
class GoTrueClient:
    settings: Settings
    transport: httpx.AsyncBaseTransport | None = None
    _client: httpx.AsyncClient | None = field(default=None, init=False, repr=False)

    def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.settings.auth_url.rstrip("/"),
                timeout=self.settings.auth_timeout_seconds,
                transport=self.transport,
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def _service_token(self) -> str:
        raw = self.settings.auth_service_key.get_secret_value()
        if not raw:
            raise AuthProviderUnavailableError("AUTH_SERVICE_KEY is not configured")
        key = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
        now = int(time.time())
        return jwt.encode(
            {"role": "service_role", "iat": now, "exp": now + 60, "iss": "heloyu-api"},
            key,
            algorithm="HS256",
            headers={"kid": self.settings.auth_service_key_id},
        )

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        admin: bool = False,
        bearer: str | None = None,
        forwarded_for: str | None = None,
    ) -> Any:
        headers: dict[str, str] = {}
        if admin:
            headers["Authorization"] = f"Bearer {self._service_token()}"
        elif bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        if forwarded_for:
            headers["X-Forwarded-For"] = forwarded_for
        try:
            response = await self._http().request(method, path, json=json, params=params, headers=headers)
        except httpx.HTTPError as error:
            raise AuthProviderUnavailableError(f"{method} {path}: {type(error).__name__}") from error
        if response.status_code >= 500:
            raise AuthProviderUnavailableError(f"{method} {path}: HTTP {response.status_code}")
        if response.status_code >= 400:
            try:
                body = response.json()
            except ValueError:
                body = {}
            code = body.get("error_code") or body.get("error") or f"http_{response.status_code}"
            raise AuthProviderError(response.status_code, str(code), str(body.get("msg") or ""))
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    # --- admin -------------------------------------------------------------------------------------
    async def generate_link(
        self,
        link_type: LinkType,
        email: str,
        *,
        password: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> GeneratedLink:
        body: dict[str, Any] = {"type": link_type, "email": email}
        if password is not None:
            body["password"] = password
        if data:
            body["data"] = data
        result = await self._request("POST", "/admin/generate_link", json=body, admin=True)
        return GeneratedLink(
            user=ProviderUser.from_json(result),
            hashed_token=str(result["hashed_token"]),
            email_otp=str(result["email_otp"]),
        )

    async def find_user_by_email(self, email: str) -> ProviderUser | None:
        wanted = email.strip().lower()
        result = await self._request(
            "GET", "/admin/users", params={"filter": wanted, "per_page": 50}, admin=True
        )
        for data in result.get("users") or []:
            if (data.get("email") or "").lower() == wanted:
                return ProviderUser.from_json(data)
        return None

    async def get_user(self, user_id: str) -> ProviderUser:
        return ProviderUser.from_json(await self._request("GET", f"/admin/users/{user_id}", admin=True))

    async def create_user(self, email: str, password: str, *, email_confirm: bool) -> ProviderUser:
        body = {"email": email, "password": password, "email_confirm": email_confirm}
        return ProviderUser.from_json(await self._request("POST", "/admin/users", json=body, admin=True))

    async def delete_user(self, user_id: str) -> None:
        await self._request("DELETE", f"/admin/users/{user_id}", admin=True)

    async def set_banned(self, user_id: str, banned: bool) -> None:
        duration = "876000h" if banned else "none"
        await self._request("PUT", f"/admin/users/{user_id}", json={"ban_duration": duration}, admin=True)

    # --- user flows ---------------------------------------------------------------------------------
    async def verify_otp(self, verify_type: VerifyType, email: str, code: str) -> ProviderSession:
        body = {"type": verify_type, "email": email, "token": code}
        return ProviderSession.from_json(await self._request("POST", "/verify", json=body))

    async def sign_in_password(
        self, email: str, password: str, *, client_ip: str | None = None
    ) -> ProviderSession:
        body = {"email": email, "password": password}
        result = await self._request(
            "POST", "/token", params={"grant_type": "password"}, json=body, forwarded_for=client_ip
        )
        return ProviderSession.from_json(result)

    async def refresh(self, refresh_token: str) -> ProviderSession:
        result = await self._request(
            "POST", "/token", params={"grant_type": "refresh_token"}, json={"refresh_token": refresh_token}
        )
        return ProviderSession.from_json(result)

    async def exchange_code(self, auth_code: str, code_verifier: str) -> ProviderSession:
        result = await self._request(
            "POST",
            "/token",
            params={"grant_type": "pkce"},
            json={"auth_code": auth_code, "code_verifier": code_verifier},
        )
        return ProviderSession.from_json(result)

    async def logout(self, access_token: str, scope: Literal["local", "global", "others"] = "local") -> None:
        await self._request("POST", "/logout", params={"scope": scope}, bearer=access_token)

    async def update_password(self, access_token: str, password: str) -> None:
        await self._request("PUT", "/user", json={"password": password}, bearer=access_token)

    # --- TOTP (staff; docs/decisions/0007-staff-administration.md) -------------------------------------
    async def factors(self, access_token: str) -> list[Factor]:
        """The signed-in user's factors (GET /user lists them)."""
        result = await self._request("GET", "/user", bearer=access_token)
        return [Factor.from_json(data) for data in result.get("factors") or []]

    async def enroll_totp(self, access_token: str, friendly_name: str, issuer: str) -> TotpEnrolment:
        body = {"factor_type": "totp", "friendly_name": friendly_name, "issuer": issuer}
        result = await self._request("POST", "/factors", json=body, bearer=access_token)
        totp = result.get("totp") or {}
        return TotpEnrolment(
            factor_id=str(result["id"]),
            secret=str(totp.get("secret", "")),
            uri=str(totp.get("uri", "")),
            qr_code=_svg_data_uri(str(totp.get("qr_code", ""))),
        )

    async def unenroll(self, access_token: str, factor_id: str) -> None:
        await self._request("DELETE", f"/factors/{factor_id}", bearer=access_token)

    async def verify_totp(self, access_token: str, factor_id: str, code: str) -> ProviderSession:
        """Challenge then verify; the new session is aal2."""
        challenge = await self._request("POST", f"/factors/{factor_id}/challenge", bearer=access_token)
        body = {"challenge_id": str(challenge["id"]), "code": code}
        result = await self._request("POST", f"/factors/{factor_id}/verify", json=body, bearer=access_token)
        return ProviderSession.from_json(result)

    async def admin_delete_factors(self, user_id: str) -> int:
        """Removes every factor of a user (an administrator resetting a lost authenticator)."""
        result = await self._request("GET", f"/admin/users/{user_id}/factors", admin=True)
        removed = 0
        for data in result or []:
            await self._request("DELETE", f"/admin/users/{user_id}/factors/{data['id']}", admin=True)
            removed += 1
        return removed

    async def jwks(self) -> dict[str, Any]:
        result: dict[str, Any] = await self._request("GET", "/.well-known/jwks.json")
        return result

    def authorize_url(self, provider: str, code_challenge: str) -> str:
        query = urllib.parse.urlencode(
            {
                "provider": provider,
                "redirect_to": self.settings.app_auth_redirect,
                "code_challenge": code_challenge,
                "code_challenge_method": "s256",
            }
        )
        return f"{self.settings.auth_public_url.rstrip('/')}/authorize?{query}"


@lru_cache
def get_auth_provider() -> GoTrueClient:
    return GoTrueClient(get_settings())
