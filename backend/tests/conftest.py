"""
Test isolation.

Settings are read when `config.settings` is first imported, so the
environment must be configured here, before any test module imports
application code.
"""

import atexit
import os
import shutil
import tempfile

# Tests always run in the "testing" environment (the only environment
# in which the mock provider may exist) with no real provider key.
os.environ["ENVIRONMENT"] = "testing"

os.environ["JWT_SECRET"] = (
    "agentforge-test-only-secret-never-use-in-production-2026"
)
os.environ["GEMINI_API_KEY"] = ""
os.environ["ALLOW_UNAUTHENTICATED_EXECUTE"] = "true"
os.environ.pop("ENABLE_UNSAFE_TOOLS", None)


# Never write a database into the working directory / repository.
_tmp_dir = tempfile.mkdtemp(prefix="agentforge-tests-")
os.environ["SQLITE_PATH"] = os.path.join(_tmp_dir, "test.db")



atexit.register(shutil.rmtree, _tmp_dir, ignore_errors=True)
