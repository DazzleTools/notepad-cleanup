"""Red-green for test_timeout_through_wrapper_is_bounded_and_kills_the_tree.

Reverts the BEHAVIOUR of the fix (tree kill -> direct-child kill, as the old code
did) without touching the API, then runs the test. Expected: RED.
"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from notepad_cleanup import organizer  # noqa: E402


class RevertTreeKill:
    def pytest_configure(self, config):
        organizer._kill_process_tree = lambda proc: proc.kill()


rc = pytest.main(
    ["-q", "-p", "no:cacheprovider",
     str(Path(__file__).resolve().parents[2] / "test_organizer_invoke.py")
     + "::test_timeout_through_wrapper_is_bounded_and_kills_the_tree"],
    plugins=[RevertTreeKill()],
)
print("\nRED (anchor confirmed)" if rc == 1 else f"\nNOT RED (rc={rc}) -- test is a guard, not an anchor")
