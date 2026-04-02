from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_docker_compose_defines_app_worker_and_cloudflared():
    compose_path = REPO_ROOT / "docker-compose.yml"

    assert compose_path.exists()

    content = compose_path.read_text(encoding="utf-8")
    assert "app:" in content
    assert "worker:" in content
    assert "cloudflared:" in content
    assert "127.0.0.1:8000:8000" in content
    assert "./deploy/cloudflared/config.yml:/etc/cloudflared/config.yml:ro" in content
    assert "profiles:" in content
    assert '- tunnel' in content or '"tunnel"' in content


def test_cloudflared_config_restricts_public_access_to_callback_path():
    config_path = REPO_ROOT / "deploy" / "cloudflared" / "config.yml"

    assert config_path.exists()

    content = config_path.read_text(encoding="utf-8")
    assert "hostname: wechat.yinyanbo.eu.org" in content
    assert "path: /wechat/callback" in content
    assert "service: http://app:8000" in content
    assert "service: http_status:404" in content


def test_deployment_docs_include_docker_and_tunnel_variables():
    env_example_path = REPO_ROOT / ".env.example"
    readme_path = REPO_ROOT / "README.md"

    env_example = env_example_path.read_text(encoding="utf-8")
    readme = readme_path.read_text(encoding="utf-8")

    assert "TUNNEL_TOKEN=" in env_example
    assert "LINKHARBOR_SQLITE_PATH=data/linkharbor.db" in env_example
    assert "LINKHARBOR_ARCHIVE_ROOT=data/archive" in env_example
    assert "LINKHARBOR_DATA_DIR=data" in env_example
    assert "docker compose up -d --build app worker" in readme
    assert "docker compose --profile tunnel up -d cloudflared" in readme
    assert "https://wechat.yinyanbo.eu.org/wechat/callback" in readme
    assert "http://127.0.0.1:8000" in readme
    assert "Docker compose overrides these storage paths to `/data` inside the container." in readme


def test_deployment_docs_include_admin_management_variables():
    env_example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

    assert "LINKHARBOR_ADMIN_USERNAME=" in env_example
    assert "LINKHARBOR_ADMIN_PASSWORD_HASH=" in env_example
    assert "LINKHARBOR_ADMIN_SESSION_SECRET=" in env_example
    assert "http://127.0.0.1:8000/admin/login" in readme
    assert "local or intranet only" in readme


def test_deployment_docs_quote_admin_password_hash_for_dotenv_files():
    env_example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

    assert (
        "LINKHARBOR_ADMIN_PASSWORD_HASH='pbkdf2_sha256$600000$"
        "replace-with-generated-salt$replace-with-generated-digest'"
    ) in env_example
    assert "Wrap the admin password hash in single quotes inside `.env` files." in readme
