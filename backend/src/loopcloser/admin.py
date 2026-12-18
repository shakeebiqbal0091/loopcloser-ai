"""Owner-run account administration (ADR-027 #2, #5, #8). Run locally from
`backend/`, with database access; there is no API endpoint for any of this.

    uv run python -m loopcloser.admin provision-user --email E --display-name N --timezone TZ
    uv run python -m loopcloser.admin link-identity --user-id UUID
    uv run python -m loopcloser.admin unlink-identity --user-id UUID
    uv run python -m loopcloser.admin disable-user --user-id UUID
    uv run python -m loopcloser.admin enable-user --user-id UUID
    uv run python -m loopcloser.admin show-user --user-id UUID
    uv run python -m loopcloser.admin check-token

`link-identity` asks for a freshly issued Auth0 access token (hidden input,
never stored or printed), validates it exactly as the REST API does, and takes
the issuer and subject only from the validated token. Nothing is ever matched
or linked by email. Every change is recorded as an audit event.

`check-token` changes nothing: it reads a token the same hidden way and shows
only its header and claims (never the token) and whether the REST API's
validator accepts it.
"""

from __future__ import annotations

import argparse
import getpass
import sys
import uuid

import jwt
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.orm import Session

from loopcloser.auth import InvalidToken, TokenVerifier, build_signing_keys
from loopcloser.config import UnsafeConfiguration, get_settings
from loopcloser.persistence.db import get_engine, make_session_factory
from loopcloser.persistence.models import User
from loopcloser.services import accounts
from loopcloser.services.commitments import workspaces_for_user

#: A link must use a token issued within this window ("freshly issued", ADR-027 #5).
MAX_TOKEN_AGE = timedelta(minutes=15)


def describe_user(session: Session, user: User) -> str:
    link = accounts.active_identity(session, user.id)
    lines = [f"User {user.id}", f"  name:     {user.display_name}", f"  email:    {user.email}",
             f"  status:   {'DISABLED since ' + user.disabled_at.isoformat() if user.disabled_at else 'enabled'}",
             f"  identity: {link.issuer} | {link.subject}" if link else "  identity: (none linked)"]
    lines += [f"  {ws.type:<13} workspace {ws.id}" for ws in workspaces_for_user(session, user.id)]
    return "\n".join(lines)


def run_link_identity(session: Session, *, user_id: uuid.UUID, verifier: TokenVerifier,
                      read_token: Callable[[], str], confirm: Callable[[str], str],
                      out: Callable[[str], None], now: datetime | None = None) -> bool:
    """Interactive link: validate a fresh token, show exactly what will be
    linked, require the User id to be typed again, then link. Returns True
    only if a link was recorded."""
    user = session.get(User, user_id)
    if user is None:
        out(f"No User with id {user_id}. Nothing was changed.")
        return False
    try:
        identity = verifier.verify(read_token().strip())
    except InvalidToken as exc:
        out(f"The token was refused ({exc.reason}). Nothing was changed.")
        return False
    now = now or datetime.now(timezone.utc)
    age = None if identity.issued_at is None else now - identity.issued_at
    if age is None or not (-timedelta(minutes=1) <= age <= MAX_TOKEN_AGE):
        out("The token is not freshly issued (older than 15 minutes or without an issue time). "
            "Sign in again for a new token. Nothing was changed.")
        return False
    out(describe_user(session, user))
    out(f"Identity to link: issuer {identity.issuer}  subject {identity.subject}")
    if confirm("Type the User id again to link this identity: ").strip() != str(user.id):
        out("Not confirmed. Nothing was changed.")
        return False
    try:
        accounts.link_identity(session, user_id=user.id, identity=identity)
    except accounts.AccountError as exc:
        out(str(exc))
        return False
    out("Linked. Recorded as an audit event.")
    return True


def run_check_token(*, verifier: TokenVerifier, read_token: Callable[[], str],
                    out: Callable[[str], None], now: datetime | None = None) -> bool:
    """Show a token's header and claims and whether the REST API would accept
    it. Read-only. The unverified decode is for display only; acceptance is
    decided solely by the production validator."""
    token = read_token().strip()
    try:
        header = jwt.get_unverified_header(token)
        claims = jwt.decode(token, options={"verify_signature": False})
    except jwt.PyJWTError:
        out("This is not a JWT access token (an opaque token, or something else was pasted). "
            "Make sure the sign-in requested this API's audience.")
        return False
    now = now or datetime.now(timezone.utc)

    def when(name: str) -> str:
        value = claims.get(name)
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return "(absent)"
        moment = datetime.fromtimestamp(value, timezone.utc)
        minutes = round((moment - now).total_seconds() / 60)
        return f"{moment.isoformat()} ({'in ' + str(minutes) if minutes >= 0 else str(-minutes) + ' ago'} min)"

    out(f"alg: {header.get('alg')}    kid: {header.get('kid')}    typ: {header.get('typ')}")
    out(f"iss: {claims.get('iss')}")
    out(f"aud: {claims.get('aud')}")
    out(f"sub: {claims.get('sub')}")
    out(f"iat: {when('iat')}    exp: {when('exp')}    nbf: {when('nbf')}")
    if "gty" in claims:
        out(f"gty: {claims['gty']}")
    try:
        verifier.verify(token)
    except InvalidToken as exc:
        out(f"REFUSED by the REST API validator: {exc.reason}.")
        return False
    out("ACCEPTED by the REST API validator (signature, algorithm, issuer, audience, time and subject).")
    return True


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m loopcloser.admin", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("provision-user", help="Create a User with Personal and Professional workspaces.")
    p.add_argument("--email", required=True)
    p.add_argument("--display-name", required=True)
    p.add_argument("--timezone", required=True, help="IANA name, for example Asia/Karachi.")
    for name, text in (("link-identity", "Link a fresh Auth0 sign-in to a User."),
                       ("unlink-identity", "End a User's linked sign-in."),
                       ("disable-user", "Refuse all requests from a User."),
                       ("enable-user", "Allow a disabled User again."),
                       ("show-user", "Show a User, their identity and workspaces.")):
        sub.add_parser(name, help=text).add_argument("--user-id", required=True, type=uuid.UUID)
    sub.add_parser("check-token", help="Show a token's claims and whether the API accepts it.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    settings = get_settings()
    session = make_session_factory(get_engine())()
    try:
        if args.command == "provision-user":
            try:
                ZoneInfo(args.timezone)
            except (ZoneInfoNotFoundError, ValueError):
                raise accounts.AccountError(f"Unknown timezone {args.timezone!r}; use an IANA name.") from None
            user = accounts.provision_user(session, email=args.email, display_name=args.display_name,
                                           timezone_name=args.timezone)
            print(describe_user(session, user))
        elif args.command in ("link-identity", "check-token"):
            verifier = TokenVerifier(issuer=settings.auth_issuer, audience=settings.auth_audience,
                                     keys=build_signing_keys(settings))
            if args.command == "check-token":
                return 0 if run_check_token(
                    verifier=verifier, out=print,
                    read_token=lambda: getpass.getpass("Paste the access token (hidden): ")) else 1
            ok = run_link_identity(
                session, user_id=args.user_id, verifier=verifier,
                read_token=lambda: getpass.getpass("Paste a freshly issued access token (hidden): "),
                confirm=input, out=print)
            return 0 if ok else 1
        elif args.command == "unlink-identity":
            accounts.unlink_identity(session, user_id=args.user_id)
            print("Unlinked. Recorded as an audit event.")
        elif args.command in ("disable-user", "enable-user"):
            accounts.set_user_disabled(session, user_id=args.user_id,
                                       disabled=args.command == "disable-user")
            print(f"Account {'disabled' if args.command == 'disable-user' else 'enabled'}. "
                  "Recorded as an audit event.")
        else:
            user = session.get(User, args.user_id)
            print(describe_user(session, user) if user else f"No User with id {args.user_id}.")
        return 0
    except (accounts.AccountError, UnsafeConfiguration) as exc:
        print(exc, file=sys.stderr)
        return 1
    finally:
        session.close()


if __name__ == "__main__":
    sys.exit(main())
