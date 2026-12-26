
import asyncio
import uuid

import httpx

BASE_URL = "http://127.0.0.1:8000"
PASSWORD = "AgentForgeSecurityTest2026!"


def print_result(name, passed, details=""):
    status = "PASS" if passed else "FAIL"
    print(f"[{status}] {name}")
    if details:
        print(f"       {details}")


async def register_user(client, suffix):
    unique_id = uuid.uuid4().hex[:10]

    response = await client.post(
        "/auth/register",
        json={
            "email": f"security_{suffix}_{unique_id}@example.com",
            "username": f"security_{suffix}_{unique_id}",
            "password": PASSWORD,
        },
    )

    if response.status_code != 201:
        raise RuntimeError(
            f"Registration failed: {response.status_code} {response.text}"
        )

    return response.json()


async def main():
    print("\n=== AgentForge Authentication Security Tests ===\n")

    async with httpx.AsyncClient(
        base_url=BASE_URL,
        timeout=30.0,
    ) as client:

        # Test 1: Create user and rotate refresh token
        print("TEST 1: Refresh-token rotation")

        user_a = await register_user(client, "rotation")

        old_refresh = user_a["refresh_token"]
        access_a = user_a["access_token"]

        refresh_response = await client.post(
            "/auth/refresh",
            json={"refresh_token": old_refresh},
        )

        rotation_passed = refresh_response.status_code == 200

        print_result(
            "Refresh token accepted",
            rotation_passed,
            f"HTTP {refresh_response.status_code}",
        )

        if not rotation_passed:
            print("Response:", refresh_response.text)
            print("\nCannot continue rotation tests.")
            return

        rotated_data = refresh_response.json()
        new_refresh = rotated_data["refresh_token"]
        new_access = rotated_data["access_token"]

        print_result(
            "Refresh token rotated",
            new_refresh != old_refresh,
        )

        # Test 2: Reuse the old refresh token
        print("\nTEST 2: Refresh-token reuse detection")

        reuse_response = await client.post(
            "/auth/refresh",
            json={"refresh_token": old_refresh},
        )

        reuse_rejected = reuse_response.status_code in (400, 401, 403)

        print_result(
            "Old refresh token reuse rejected",
            reuse_rejected,
            f"HTTP {reuse_response.status_code}",
        )

        # Reuse detection should revoke the token family.
        family_response = await client.post(
            "/auth/refresh",
            json={"refresh_token": new_refresh},
        )

        family_revoked = family_response.status_code in (400, 401, 403)

        print_result(
            "Rotated token family revoked after reuse",
            family_revoked,
            f"HTTP {family_response.status_code}",
        )

        # Test 3: Separate user for logout
        print("\nTEST 3: Logout and access-token revocation")

        user_b = await register_user(client, "logout")

        logout_access = user_b["access_token"]
        logout_refresh = user_b["refresh_token"]

        headers = {
            "Authorization": f"Bearer {logout_access}"
        }

        before_logout = await client.get(
            "/auth/me",
            headers=headers,
        )

        print_result(
            "Access token works before logout",
            before_logout.status_code == 200,
            f"HTTP {before_logout.status_code}",
        )

        logout_response = await client.post(
            "/auth/logout",
            json={"refresh_token": logout_refresh},
            headers=headers,
        )

        logout_passed = logout_response.status_code in (200, 204)

        print_result(
            "Logout successful",
            logout_passed,
            f"HTTP {logout_response.status_code}",
        )

        # Test 4: Reuse access token after logout
        print("\nTEST 4: Revoked access-token rejection")

        after_logout = await client.get(
            "/auth/me",
            headers=headers,
        )

        access_revoked = after_logout.status_code == 401

        print_result(
            "Revoked access token rejected",
            access_revoked,
            f"HTTP {after_logout.status_code}",
        )

        print("\n=== SECURITY TEST SUMMARY ===")

        checks = [
            rotation_passed,
            new_refresh != old_refresh,
            reuse_rejected,
            family_revoked,
            before_logout.status_code == 200,
            logout_passed,
            access_revoked,
        ]

        print(f"Passed: {sum(checks)}/{len(checks)}")

        if all(checks):
            print("All authentication security checks passed.")
        else:
            print("Some checks failed. Review the results above.")


if __name__ == "__main__":
    asyncio.run(main())
