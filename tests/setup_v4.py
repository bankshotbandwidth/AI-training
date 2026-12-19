"""Create a project venv, reuse local Chrome if present and test without an API key."""
from pathlib import Path
import os
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*args, check=True):
    # Do not send model credentials to installers or browser processes.
    env = {k: v for k, v in os.environ.items() if k.upper() not in
           {"POSTER_ALIYUN_API_KEY", "DEEPSEEK_API_KEY", "POSTER_1017_API_KEY", "OPENAI_API_KEY"}}
    env["PYTHONUTF8"] = "1"
    return subprocess.run([str(PYTHON), *args], cwd=ROOT, env=env, check=check)


def main():
    if sys.version_info < (3, 10):
        raise SystemExit("Python 3.10+ required")
    if not PYTHON.is_file():
        venv.create(ENV, with_pip=True)
    run("-m", "pip", "install", "--disable-pip-version-check", "--no-cache-dir",
        "-r", "tests/requirements-v4.txt")
    browser = run("-c", """
from pathlib import Path
from scripts.render_and_inspect import find_local_browser
from playwright.sync_api import sync_playwright
if not find_local_browser():
    with sync_playwright() as p:
        if not Path(p.chromium.executable_path).is_file():
            raise SystemExit(3)
""", check=False)
    if browser.returncode == 3:
        run("-m", "playwright", "install", "chromium")
    else:
        browser.check_returncode()
    run("tests/test_deepseek_1017_host.py")
    print("Offline checks passed. To run one billable test:")
    print(f'"{PYTHON.relative_to(ROOT)}" tests/run_deepseek_1017.py --case C03 --auto-confirm')


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
