"""The files a web host reads to put the public copy online. Only the public copy may ever be hosted."""

import fnmatch
import importlib.util
import json
import subprocess
import sys

from fastapi.testclient import TestClient

from ideagrill.config import ROOT

ENTRY = ROOT / "server.py"
IDEA = "A weekend repair corner in my neighbourhood"


def load_entry():
    spec = importlib.util.spec_from_file_location("hosted_entry", ENTRY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_entry_point_serves_the_public_copy():
    client = TestClient(load_entry().app, base_url="https://ideagrill.example")
    status = client.get("/api/status").json()
    assert (status["public"], status["mode"]) == (True, "rules")
    assert client.post("/api/play", json={"idea": IDEA, "answers": []}).status_code == 200
    assert client.get("/api/runs").status_code == 404


def test_nothing_set_on_the_host_can_turn_it_into_the_full_app(monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("ANTHROPIC_API_KEY=sk-not-a-real-key\nIDEAGRILL_AI=live\n", encoding="utf-8")
    monkeypatch.setenv("IDEAGRILL_ENV_FILE", str(env_file))
    monkeypatch.setenv("IDEAGRILL_PUBLIC", "0")
    monkeypatch.setenv("IDEAGRILL_AI", "live")
    monkeypatch.setenv("IDEAGRILL_DB", str(tmp_path / "must-not-exist.db"))
    client = TestClient(load_entry().app, base_url="https://ideagrill.example")
    status = client.get("/api/status").json()
    assert (status["public"], status["mode"], status["model"]) == (True, "rules", None)
    assert client.post("/api/runs", json={"idea": IDEA}).status_code == 404
    assert [path.name for path in tmp_path.iterdir()] == [".env"]


def test_the_entry_point_starts_without_the_packages_only_the_full_app_needs():
    """The host installs the short list in requirements.txt, so the public copy must not import the rest."""
    script = (
        "import sys\n"
        "class Missing:\n"
        "    def find_spec(self, name, path=None, target=None):\n"
        "        if name.split('.')[0] in ('anthropic', 'uvicorn', 'pytest'):\n"
        "            raise ModuleNotFoundError(name)\n"
        "sys.meta_path.insert(0, Missing())\n"
        "import runpy\n"
        f"made = runpy.run_path({str(ENTRY)!r})\n"
        "print(type(made['app']).__name__)\n"
    )
    done = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, cwd=ROOT, timeout=60)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "FastAPI"


def specs(path):
    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    return {line for line in lines if line and not line.startswith(("#", "-r"))}


def test_the_hosts_package_list_is_part_of_the_apps_own():
    hosted, full = specs(ROOT / "requirements.txt"), specs(ROOT / "backend" / "requirements.txt")
    assert hosted and hosted <= full
    assert any(line.startswith("fastapi") for line in hosted)
    assert not any(line.startswith(("anthropic", "uvicorn")) for line in hosted)


def host_settings():
    return json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))


def test_the_host_builds_the_page_before_it_serves_it():
    build = host_settings()["buildCommand"]
    assert "frontend" in build and "npm ci" in build and "npm run build" in build


def test_the_host_keeps_what_the_app_reads_and_leaves_the_rest_out():
    functions = host_settings()["functions"]
    assert list(functions) == [ENTRY.name]
    left_out = functions[ENTRY.name]["excludeFiles"].strip("{}").split(",")

    def excluded(path):
        return any(fnmatch.fnmatch(path, pattern.replace("**", "*")) for pattern in left_out)

    for needed in ("server.py", "backend/ideagrill/main.py", "backend/ideagrill/ai/rules.py", "examples/idea-tester.json",
                   "frontend/dist/index.html", "frontend/dist/assets/index-abc.js", "frontend/dist/theme.js"):
        assert not excluded(needed), needed
    for unwanted in ("frontend/node_modules/vite/index.js", "frontend/src/App.tsx", "backend/tests/test_api.py",
                     "backend/.venv/bin/python", "docs/img/start.png", "tmp/server.log", "data/ideagrill.db", ".env"):
        assert excluded(unwanted), unwanted


def test_the_upload_leaves_out_everything_git_keeps_private():
    """With this file present the host's tool may stop reading .gitignore, so it has to stand on its own."""
    upload = specs(ROOT / ".vercelignore")
    for private in (".env", ".env.*", "tmp/", "CLAUDE.local.md", "*.db", "*.sqlite3", ".venv/", "node_modules/", "data/"):
        assert private in upload, private
    kept_private = specs(ROOT / ".gitignore") - {"!.env.example", "dist/", "__pycache__/", "*.pyc", ".pytest_cache/", ".DS_Store"}
    assert kept_private <= upload, kept_private - upload


def test_the_examples_named_above_exist():
    assert (ROOT / "examples" / "idea-tester.json").is_file()


def test_a_push_to_git_never_puts_a_new_version_online():
    """Every commit here is pushed at once. Going online is a separate step that the owner says yes to."""
    assert host_settings()["git"] == {"deploymentEnabled": False}
