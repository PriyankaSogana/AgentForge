
import asyncio
import getpass
import uuid

import httpx

BASE_URL = "http://127.0.0.1:8000"


async def main():
    unique_id = uuid.uuid4().hex[:10]

    email = f"agentforge_test_{unique_id}@example.com"
    username = f"agentforge_{unique_id}"

    print("\n=== AgentForge End-to-End Runtime Test ===\n")

    password = getpass.getpass(
        "Enter a test password (minimum 12 characters, letters and digits): "
    )

    async with httpx.AsyncClient(
        base_url=BASE_URL,
        timeout=180.0,
    ) as client:

        # 1. Register user
        print("\n[1/4] Registering test user...")

        response = await client.post(
            "/auth/register",
            json={
                "email": email,
                "username": username,
                "password": password,
            },
        )

        print("Registration status:", response.status_code)

        if response.status_code not in (200, 201):
            print("Registration failed:", response.text)
            return

        auth_data = response.json()

        access_token = auth_data["access_token"]
        refresh_token = auth_data["refresh_token"]

        print("Registration successful.")
        print("User ID:", auth_data["user"]["id"])

        headers = {
            "Authorization": f"Bearer {access_token}"
        }

        # 2. Validate authenticated profile
        print("\n[2/4] Validating authenticated user...")

        response = await client.get(
            "/auth/me",
            headers=headers,
        )

        print("Profile status:", response.status_code)

        if response.status_code != 200:
            print("Profile validation failed:", response.text)
            return

        print("Authenticated profile:", response.json())

        # 3. Check planner endpoint
        print("\n[3/4] Checking runtime planner...")

        response = await client.get("/runtime/planner")

        print("Planner status:", response.status_code)

        if response.status_code != 200:
            print("Planner request failed:", response.text)
            return

        print("Planner response:", response.json())

        # 4. Execute real runtime task
        print("\n[4/4] Executing runtime task...")

        goal = (
            "Use the calculator tool to calculate 1847 multiplied by 293. "
            "Return the calculation and final result."
        )

        response = await client.post(
            "/runtime/execute",
            params={"goal": goal},
            headers=headers,
        )

        print("Runtime status:", response.status_code)

        try:
            result = response.json()
        except ValueError:
            print("Non-JSON response:", response.text)
            return

        print("\nRuntime response:")
        print(result)

        if response.status_code == 200:
            print("\nRuntime request completed at HTTP level.")
            print("Inspect the response status and result before declaring success.")
        else:
            print("\nRuntime execution did not succeed.")
            print("Response:", response.text)

        print("\n=== Test Finished ===")


if __name__ == "__main__":
    asyncio.run(main())
