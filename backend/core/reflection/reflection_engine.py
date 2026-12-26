
"""AI reflection combined with deterministic execution verification."""

import json
import logging

from core.reflection.result_verifier import ResultVerifier

logger = logging.getLogger(__name__)


class ReflectionEngine:
    def __init__(self, provider=None, verifier=None):
        self.provider = provider
        self.verifier = verifier or ResultVerifier()

    async def evaluate(self, goal, result, context, tasks=None):
        """Evaluate execution evidence first, then assess objective quality."""

        if tasks is None:
            return {
                "success": False,
                "verified": False,
                "retry": False,
                "reason": "Task execution evidence was not supplied.",
                "verification": {},
            }

        deterministic = self.verifier.verify(tasks)

        verification = {
            "success": deterministic.success,
            "verified": deterministic.verified,
            "reason": deterministic.reason,
            "checks": deterministic.checks,
        }

        if not deterministic.success:
            failed = any(
                not check["passed"]
                and check["check"] == "execution_status"
                for check in deterministic.checks
            )

            return {
                "success": False,
                "verified": False,
                "retry": failed,
                "reason": deterministic.reason,
                "verification": verification,
            }

        if not self.provider:
            return {
                "success": False,
                "verified": False,
                "retry": False,
                "reason": (
                    "Deterministic checks passed, but the AI reflection "
                    "provider is unavailable."
                ),
                "verification": verification,
            }

        prompt = f"""
You are an independent result evaluator.

Evaluate whether the execution result actually satisfies the original goal.

Original goal:
{goal}

Execution result:
{str(result)[:12000]}

Deterministic verification:
{json.dumps(verification, default=str)[:6000]}

Return ONLY a JSON object with this exact structure:
{{
  "success": true,
  "verified": true,
  "retry": false,
  "reason": "Explain the assessment"
}}

Rules:
- success must be true only if the original goal was actually achieved.
- verified must be true only if the supplied result provides sufficient evidence.
- retry must be true only if a retry could reasonably correct the failure.
- Do not invent evidence.
- If the result is insufficient, set success and verified to false.
"""

        try:
            response = await self.provider.generate(prompt, context)
            parsed = self.parse_response(response.content)

        except Exception:
            logger.exception("AI reflection failed")
            return {
                "success": False,
                "verified": False,
                "retry": False,
                "reason": "AI reflection could not be completed.",
                "verification": verification,
            }

        if not isinstance(parsed, dict):
            return {
                "success": False,
                "verified": False,
                "retry": False,
                "reason": "Invalid reflection response.",
                "verification": verification,
            }

        success = parsed.get("success") is True
        verified = parsed.get("verified") is True

        return {
            "success": success and verified,
            "verified": verified,
            "retry": parsed.get("retry") is True and not (success and verified),
            "reason": str(parsed.get("reason", "No explanation supplied."))[:2000],
            "verification": verification,
        }

    @staticmethod
    def parse_response(content):
        if not isinstance(content, str):
            return None

        try:
            return json.loads(content)
        except (ValueError, TypeError):
            start = content.find("{")
            end = content.rfind("}")

            if start < 0 or end <= start:
                return None

            try:
                return json.loads(content[start:end + 1])
            except (ValueError, TypeError):
                return None
