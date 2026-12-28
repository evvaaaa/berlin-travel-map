import subprocess
import sys

from berlin_travel_map import __version__


def test_cli_version():
    cmd = [sys.executable, "-m", "berlin_travel_map", "--version"]
    assert subprocess.check_output(cmd).decode().strip() == __version__
