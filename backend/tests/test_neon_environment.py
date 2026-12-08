"""Server-side dotenv precedence without using real credentials or a database."""
from app.config.settings import Settings


def test_backend_file_overrides_project_neon_defaults(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    project = tmp_path / "project.env.local"
    backend = tmp_path / "backend.env.local"
    project.write_text("DATABASE_URL=sqlite:///project-test.db\n")
    backend.write_text("DATABASE_URL=sqlite:///backend-test.db\n")
    configured = Settings(_env_file=(project, backend))
    assert configured.DATABASE_URL == "sqlite:///backend-test.db"


def test_runtime_environment_overrides_neon_file(tmp_path, monkeypatch):
    local = tmp_path / "local.env"
    local.write_text("DATABASE_URL=sqlite:///file-test.db\n")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///isolated-runtime-test.db")
    assert Settings(_env_file=local).DATABASE_URL == "sqlite:///isolated-runtime-test.db"


def test_neon_file_location_does_not_depend_on_working_directory(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    paths = Settings.model_config["env_file"]
    assert all(path.is_absolute() for path in paths)
    assert paths[0].name == ".env.local"
    assert paths[0].parent == paths[1].parent.parent
