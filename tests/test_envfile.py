from pathlib import Path

from app.config.envfile import base_dir, find_env_file


def _find(tmp_path, frozen, env=None):
    return find_env_file(frozen=frozen, project_root=tmp_path / "proj", executable_dir=tmp_path / "exe",
                         user_dir=tmp_path / "user", env=env or {})


def test_development_reads_the_project_env(tmp_path):
    (tmp_path / "proj").mkdir()
    (tmp_path / "proj" / ".env").write_text("A=1")
    assert _find(tmp_path, False) == tmp_path / "proj" / ".env"


def test_build_reads_only_the_env_next_to_the_executable(tmp_path):
    """Portable: el .env de la carpeta del usuario (p. ej. de pruebas antiguas) NO se mira nunca."""
    (tmp_path / "user").mkdir()
    (tmp_path / "user" / ".env").write_text("A=1")
    assert _find(tmp_path, True) is None
    (tmp_path / "exe").mkdir()
    (tmp_path / "exe" / ".env").write_text("A=1")
    assert _find(tmp_path, True) == tmp_path / "exe" / ".env"


def test_explicit_env_file_wins_and_a_missing_one_is_not_replaced(tmp_path):
    (tmp_path / "exe").mkdir()
    (tmp_path / "exe" / ".env").write_text("A=1")
    other = tmp_path / "otro.env"
    other.write_text("A=2")
    assert _find(tmp_path, True, {"SONGSCANNER_ENV_FILE": str(other)}) == other
    assert _find(tmp_path, True, {"SONGSCANNER_ENV_FILE": str(tmp_path / "nada.env")}) is None


def test_relative_paths_count_from_the_project_or_from_the_env_folder(tmp_path):
    assert base_dir(frozen=False, project_root=tmp_path / "p", executable_dir=tmp_path / "e", env_file=None) == tmp_path / "p"
    assert base_dir(frozen=True, project_root=tmp_path / "p", executable_dir=tmp_path / "e",
                    env_file=tmp_path / "u" / ".env") == tmp_path / "u"
    assert base_dir(frozen=True, project_root=tmp_path / "p", executable_dir=tmp_path / "e", env_file=None) == tmp_path / "e"
