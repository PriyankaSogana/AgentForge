"""
Secure password hashing and verification using Argon2id.
"""

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class PasswordService:
    """Handles secure password hashing and verification."""

    def __init__(self) -> None:
        self._hasher = PasswordHasher(
            time_cost=3,
            memory_cost=65536,
            parallelism=4,
            hash_len=32,
            salt_len=16,
        )

    def hash_password(self, password: str) -> str:
        """Hash a password using Argon2id."""

        if not isinstance(password, str) or not password:
            raise ValueError("Password cannot be empty.")

        return self._hasher.hash(password)

    def verify_password(
        self,
        password: str,
        password_hash: str,
    ) -> bool:
        """Verify a password against its stored hash."""

        if not isinstance(password, str) or not password:
            return False

        if not isinstance(password_hash, str) or not password_hash:
            return False

        try:
            return self._hasher.verify(password_hash, password)
        except (
            VerifyMismatchError,
            VerificationError,
            InvalidHashError,
            TypeError,
            ValueError,
        ):
            return False

    def needs_rehash(self, password_hash: str) -> bool:
        """Check whether the stored hash needs upgrading."""

        try:
            return self._hasher.check_needs_rehash(password_hash)
        except (VerificationError, InvalidHashError, TypeError, ValueError):
            return True
