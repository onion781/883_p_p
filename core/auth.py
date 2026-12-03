

from html import escape
from core.ui import apply_theme, sidebar_navigation

import hashlib
import hmac
import os

import streamlit

from core.database import get_connection, init_db


PBKDF2_ITERATIONS = 200_000
ROLES = ("student", "staff", "admin")
ROLE_LABELS = {
    "student": "Student",
    "staff": "Staff",
    "admin": "Admin",
}
SESSION_USER_KEY = "auth_user"

# Prototype demo accounts, created only when the users table is empty.
SEED_USERS = (
    ("admin", "000", "admin", "System Administrator"),
    ("staff", "000", "staff", "Demo Staff"),
    ("student", "000", "student", "Demo Student"),
)


def hash_password(password, salt=None):
    """Return 'salt_hex$digest_hex' for storage."""
    if salt is None:
        salt = os.urandom(16)

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password, stored_hash):
    try:
        salt_hex, _ = stored_hash.split("$", 1)
    except ValueError:
        return False

    candidate = hash_password(password, bytes.fromhex(salt_hex))
    return hmac.compare_digest(candidate, stored_hash)


def create_user(username, password, role, display_name=""):
    if role not in ROLES:
        raise ValueError(f"Unknown role: {role}")

    connection = get_connection()
    try:
        with connection:
            connection.execute(
                """
                INSERT INTO users (username, password_hash, role, display_name)
                VALUES (?, ?, ?, ?)
                """,
                (
                    username.strip(),
                    hash_password(password),
                    role,
                    display_name.strip(),
                ),
            )
    finally:
        connection.close()


def authenticate(username, password):
    """Return the user record on success, otherwise None."""
    connection = get_connection()
    try:
        row = connection.execute(
            """
            SELECT username, password_hash, role, display_name
            FROM users
            WHERE username = ?
            """,
            (username.strip(),),
        ).fetchone()
    finally:
        connection.close()

    if row is None or not verify_password(password, row["password_hash"]):
        return None

    return {
        "username": row["username"],
        "role": row["role"],
        "display_name": row["display_name"] or row["username"],
    }


def ensure_seed_users():
    """Create the demo accounts on first run (empty users table)."""
    init_db()

    connection = get_connection()
    try:
        count = connection.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]
    finally:
        connection.close()

    if count == 0:
        for username, password, role, display_name in SEED_USERS:
            create_user(username, password, role, display_name)


def current_user():
    return streamlit.session_state.get(SESSION_USER_KEY)


def logout():
    streamlit.session_state.pop(SESSION_USER_KEY, None)


def render_login_form():
    """Render the sign-in form; on success store the user and rerun."""
    streamlit.subheader("Welcome back")
    streamlit.caption("Sign in with your SmartCampus account to continue.")

    with streamlit.form("login_form"):
        username = streamlit.text_input("Username", max_chars=40)
        password = streamlit.text_input(
            "Password", type="password", max_chars=80
        )
        submitted = streamlit.form_submit_button("Sign in", type="primary", use_container_width=True)

    if submitted:
        user = authenticate(username, password)
        if user is None:
            streamlit.error("Incorrect username or password.")
        else:
            streamlit.session_state[SESSION_USER_KEY] = user
            streamlit.rerun()

    streamlit.caption(
        "Demo accounts: admin / staff / student. "
        "Default password: 000 (for newly created demo accounts)."
    )


def render_user_panel():
    """Sidebar panel with the current user and a sign-out button."""
    user = current_user()
    if user is None:
        return

    apply_theme()
    sidebar_navigation(user)
    with streamlit.sidebar:
        streamlit.html('<div class="sc-account"><span>Signed in</span><strong>' + escape(user['display_name']) + '</strong><small>' + escape(ROLE_LABELS.get(user['role'], user['role'])) + '</small></div>')
        if streamlit.button("Sign out", key="auth_sign_out"):
            logout()
            streamlit.rerun()


def require_login():
    """Return the signed-in user or show the login form and stop."""
    apply_theme()
    ensure_seed_users()

    user = current_user()
    if user is None:
        sidebar_navigation()
        streamlit.title("SmartCampus Sign In")
        streamlit.write(
            "Please sign in to use the SmartCampus services."
        )
        render_login_form()
        streamlit.stop()

    render_user_panel()
    return user


def require_roles(*roles):
    """Require a signed-in user whose role is in `roles`."""
    user = require_login()

    if user["role"] not in roles:
        streamlit.error(
            "Access denied: this page is limited to "
            + ", ".join(ROLE_LABELS[r] for r in roles)
            + " accounts."
        )
        streamlit.stop()

    return user