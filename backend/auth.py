"""Password hashing, revocable sessions and authenticated request scope."""
from contextlib import contextmanager
import hashlib
import hmac
import re
import secrets
from uuid import UUID

from backend.database import runtime_connection

ITERATIONS = 600_000
EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
TOKEN = re.compile(r"^[A-Za-z0-9_-]{43}$")


class InvalidCredentials(ValueError):
    pass


class Forbidden(ValueError):
    pass


def normalize_email(email):
    email = email.strip().lower()
    if len(email) > 254 or not EMAIL.fullmatch(email):
        raise ValueError("Invalid email")
    return email


def hash_password(password, salt=None):
    if not 12 <= len(password) <= 256:
        raise ValueError("Password must contain 12–256 characters")
    salt = salt if salt is not None else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password, encoded):
    if not 1 <= len(password) <= 256:
        return False
    try:
        algorithm, rounds, salt, digest = encoded.split("$")
        if algorithm != "pbkdf2_sha256" or int(rounds) != ITERATIONS:
            return False
        computed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), ITERATIONS)
        return hmac.compare_digest(computed, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


# Fixed dummy digest keeps lookup failures on the same password-verification path.
DUMMY = hash_password("unavailable-account-reference", bytes(16))


def token_hash(token):
    if not isinstance(token, str) or not TOKEN.fullmatch(token):
        raise InvalidCredentials("Invalid session")
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def login(dsn, email, password):
    normalized = normalize_email(email)
    with runtime_connection(dsn) as conn:
        account = conn.execute("SELECT * FROM stp.auth_begin_login(%s)", (normalized,)).fetchone()
        valid = verify_password(password, account["password_hash"] if account else DUMMY)
        if account:
            token = secrets.token_urlsafe(32) if valid else None
            expiry = conn.execute("SELECT stp.auth_finish_login(%s,%s,%s) AS expiry",
                (account["user_id"], valid, token_hash(token) if token else None)).fetchone()["expiry"]
        else:
            expiry = None
    # Failed-attempt updates must commit before returning the generic failure.
    if expiry is None:
        raise InvalidCredentials("Invalid email or password")
    return {"access_token": token, "token_type": "bearer", "expires_at": expiry}


@contextmanager
def authenticated(dsn, token, workspace_id: UUID | None = None):
    digest = token_hash(token)
    with runtime_connection(dsn) as conn:
        actor = conn.execute("SELECT * FROM stp.auth_identity(%s)", (digest,)).fetchone()
        if actor is None:
            raise InvalidCredentials("Invalid session")
        conn.execute("SELECT set_config('stp.actor_id',%s,true)", (str(actor["user_id"]),))
        if workspace_id is not None:
            select_workspace(conn, workspace_id)
        yield conn, actor


def select_workspace(conn, workspace_id):
    conn.execute("SELECT set_config('stp.workspace_id',%s,true)", (str(workspace_id),))
    role = conn.execute("SELECT stp.workspace_role(%s) AS role", (workspace_id,)).fetchone()["role"]
    if role is None:
        raise Forbidden("Workspace or brand unavailable")
    return role


def logout(dsn, token):
    with authenticated(dsn, token) as (conn, _):
        conn.execute("SELECT stp.auth_revoke(%s)", (token_hash(token),))


def workspace_record(conn, workspace_id):
    role = select_workspace(conn, workspace_id)
    row = conn.execute("""SELECT id, organization_id, name, mode, context_key,
           stp.auth_organization_name(id) AS organization_name
           FROM stp.workspaces WHERE id=%s""", (workspace_id,)).fetchone()
    if row is None:
        raise Forbidden("Workspace or brand unavailable")
    return {**row, "role": role}


def workspaces(dsn, token):
    with authenticated(dsn, token) as (conn, _):
        ids = conn.execute("SELECT workspace_id FROM stp.auth_memberships()").fetchall()
        return [workspace_record(conn, item["workspace_id"]) for item in ids]


def workspace_details(dsn, token, workspace_id):
    with authenticated(dsn, token, workspace_id) as (conn, _):
        return workspace_record(conn, workspace_id)


def brands(dsn, token, workspace_id):
    with authenticated(dsn, token, workspace_id) as (conn, _):
        return conn.execute("""SELECT id, name, default_currency FROM stp.brands
            WHERE workspace_id=%s AND active ORDER BY name,id""", (workspace_id,)).fetchall()


def permissions(dsn, token, workspace_id, brand_id):
    with authenticated(dsn, token, workspace_id) as (conn, _):
        role = select_workspace(conn, workspace_id)
        row = conn.execute("""SELECT id FROM stp.brands WHERE workspace_id=%s AND id=%s AND active""",
                           (workspace_id, brand_id)).fetchone()
        if row is None:
            raise Forbidden("Workspace or brand unavailable")
        result = conn.execute("""SELECT stp.can_read_brand(%s,%s) AS can_read,
            stp.can_write_brand(%s,%s) AS can_write, stp.can_review_brand(%s,%s) AS can_review""",
            (workspace_id, brand_id, workspace_id, brand_id, workspace_id, brand_id)).fetchone()
        return {"workspace_id": workspace_id, "brand_id": brand_id, "role": role, **result}
