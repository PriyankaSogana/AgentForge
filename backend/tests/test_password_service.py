import pytest

from core.security.password_service import PasswordService


@pytest.fixture
def password_service():
    return PasswordService()


def test_password_hash_is_not_plain_text(password_service):
    password = "AgentForge-Secure-Password-2026!"

    password_hash = password_service.hash_password(password)

    assert password_hash != password
    assert password_hash.startswith("$argon2id$")


def test_correct_password_verifies(password_service):
    password = "AgentForge-Secure-Password-2026!"
    password_hash = password_service.hash_password(password)

    assert password_service.verify_password(
        password,
        password_hash,
    )


def test_incorrect_password_fails(password_service):
    password_hash = password_service.hash_password(
        "Correct-Password-2026!"
    )

    assert not password_service.verify_password(
        "Incorrect-Password-2026!",
        password_hash,
    )


def test_different_hashes_for_same_password(password_service):
    password = "AgentForge-Secure-Password-2026!"

    hash_one = password_service.hash_password(password)
    hash_two = password_service.hash_password(password)

    assert hash_one != hash_two
    assert password_service.verify_password(password, hash_one)
    assert password_service.verify_password(password, hash_two)


def test_empty_password_rejected(password_service):
    with pytest.raises(ValueError):
        password_service.hash_password("")


def test_empty_password_verification_fails(password_service):
    password_hash = password_service.hash_password(
        "AgentForge-Secure-Password-2026!"
    )

    assert not password_service.verify_password("", password_hash)


def test_invalid_hash_returns_false(password_service):
    assert not password_service.verify_password(
        "some-password",
        "not-a-valid-argon2-hash",
    )


def test_needs_rehash_for_current_hash(password_service):
    password_hash = password_service.hash_password(
        "AgentForge-Secure-Password-2026!"
    )

    assert not password_service.needs_rehash(password_hash)
