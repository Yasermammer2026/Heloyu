"""Every route declares who may call it (SAF-10, plan §3.4): a route is either on the explicit public
list below or needs a verified session; every staff route needs TOTP (`aal2`) and a role permission,
except the sign-in steps. A new route that forgets its policy fails here before any request reaches it."""

from collections.abc import Iterator

from fastapi.dependencies.models import Dependant
from fastapi.routing import iter_route_contexts

from heloyu.main import create_app

# No sign-in needed: health, the sign-in steps themselves, public catalogues and the one-time export link (its
# token is the credential). Anything added here needs a reason in review.
PUBLIC = {
    ("GET", "/health"),
    ("GET", "/health/ready"),
    ("GET", "/v1/auth/options"),
    ("POST", "/v1/auth/register"),
    ("POST", "/v1/auth/verify"),
    ("POST", "/v1/auth/sign-in"),
    ("POST", "/v1/auth/refresh"),
    ("POST", "/v1/auth/password/forgot"),
    ("POST", "/v1/auth/password/reset"),
    ("GET", "/v1/auth/oauth/{provider}/authorize"),
    ("POST", "/v1/auth/oauth/exchange"),
    ("GET", "/v1/countries"),
    ("GET", "/v1/interests"),
    ("GET", "/v1/languages"),
    ("GET", "/v1/languages/{code}"),
    ("GET", "/v1/legal/{kind}"),
    ("GET", "/v1/invites/{slug}"),
    ("GET", "/v1/universities/match"),
    ("GET", "/v1/exports/{token}"),
    ("POST", "/admin/v1/auth/sign-in"),
    ("POST", "/admin/v1/auth/refresh"),
    ("POST", "/admin/v1/auth/password/forgot"),
    ("POST", "/admin/v1/auth/password/set"),
}
# Password checked, TOTP not yet: setting up and confirming the authenticator, and signing out (so a sign-in
# abandoned at the TOTP step can still be ended).
FIRST_FACTOR = {
    ("POST", "/admin/v1/auth/mfa/enrol"),
    ("POST", "/admin/v1/auth/mfa/verify"),
    ("POST", "/admin/v1/auth/sign-out"),
}
# Staff routes any signed-in member may use (with TOTP), without a role permission.
ANY_STAFF = {("GET", "/admin/v1/me")}


def _calls(dependant: Dependant) -> Iterator[str]:
    for dependency in dependant.dependencies:
        if dependency.call is not None:
            yield getattr(dependency.call, "__name__", "")
        yield from _calls(dependency)


def _routes() -> dict[tuple[str, str], set[str]]:
    routes: dict[tuple[str, str], set[str]] = {}
    # The public route walk FastAPI's OpenAPI generation uses: effective paths of included routers.
    for context in iter_route_contexts(create_app().routes):
        dependant = getattr(context, "dependant", None)
        if dependant is None or context.path is None:
            continue  # documentation routes (no dependencies)
        for method in (context.methods or set()) - {"HEAD"}:
            routes[(method, context.path)] = set(_calls(dependant))
    assert len(routes) > 50, "the route walk found too few routes"
    return routes


def test_every_route_is_public_by_name_or_needs_a_verified_session() -> None:
    routes = _routes()
    assert routes.keys() >= PUBLIC, f"stale public entries: {sorted(PUBLIC - routes.keys())}"
    unguarded = sorted(
        key for key, calls in routes.items() if key not in PUBLIC and "authenticated_claims" not in calls
    )
    assert unguarded == []
    public_but_guarded = sorted(key for key in PUBLIC if "authenticated_claims" in routes[key])
    assert public_but_guarded == []


def test_every_staff_route_needs_totp_and_a_role_permission() -> None:
    routes = _routes()
    for key, calls in routes.items():
        method, path = key
        if not path.startswith("/admin/") or key in PUBLIC:
            continue
        if key in FIRST_FACTOR:
            assert "first_factor_staff" in calls, key
            assert "staff" not in calls, key
            continue
        assert "staff" in calls, f"{method} {path} does not require TOTP (aal2)"
        permissions = {call for call in calls if call.startswith("require_")}
        if key in ANY_STAFF:
            assert permissions == set(), key
        else:
            assert len(permissions) == 1, f"{method} {path}: one role permission expected, has {permissions}"


def test_product_routes_never_accept_staff_sessions_and_staff_routes_never_accept_product_ones() -> None:
    for (method, path), calls in _routes().items():
        staff_deps = {"staff", "first_factor_staff", "_member"} & calls
        product_deps = {"restrictable_account", "any_account", "eligible_account", "active_account"} & calls
        if path.startswith("/admin/"):
            assert not product_deps, f"{method} {path}"
        else:
            assert not staff_deps, f"{method} {path}"
