from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_local_compose_profile_keeps_protected_files_behind_api_boundary():
    compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    frontend_dockerfile = (ROOT / "frontend" / "Dockerfile").read_text(encoding="utf-8")
    frontend_nginx = (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    sample = (ROOT / "deployment" / "demo-files" / "synthetic-personnel-record.txt").read_text(encoding="utf-8")

    assert '"127.0.0.1:8000:8000"' in compose
    assert "protected-files:/srv/adcs/protected:ro" in compose
    assert "adcs-state:/var/lib/adcs" in compose
    assert "read_only: true" in compose
    assert "user: \"10001:10001\"" in compose
    assert "ADCS_SECRET_KEY: ${ADCS_SECRET_KEY:?" in compose
    assert 'ADCS_COOKIE_SECURE: "false"' in compose
    assert '"127.0.0.1:8080:8080"' in compose
    assert 'http://localhost:8080' in compose
    assert 'http://127.0.0.1:8080' in compose
    assert "FROM node:24-alpine AS build" in frontend_dockerfile
    assert "RUN npm ci" in frontend_dockerfile
    assert "RUN npm run build" in frontend_dockerfile
    assert "nginxinc/nginx-unprivileged:alpine" in frontend_dockerfile
    assert "USER 101:101" in frontend_dockerfile
    assert "try_files $uri $uri/ /index.html" in frontend_nginx
    assert "proxy_pass http://api:8000/;" in frontend_nginx
    assert "/assets/" in frontend_nginx and "immutable" in frontend_nginx
    assert "--no-proxy-headers" in dockerfile
    assert "COPY src/adcs/ ./src/adcs/" in dockerfile
    assert "COPY src/ ./src/" not in dockerfile
    assert "COPY deployment/demo-files/" in dockerfile
    assert "COPY data/" not in dockerfile
    assert "data" in dockerignore
    assert ".env" in dockerignore
    assert "### Running Commands & Login Detail.txt" in dockerignore
    assert "*.zip" in dockerignore
    assert "password.txt" not in sample
    assert "Avery Example" in sample
