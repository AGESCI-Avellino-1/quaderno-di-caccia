"""scripts/esegui-aggiornamento.sh and permessi.sh in an installation of their own: what they do
with the folder shared with the container."""

import json
import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

GIT, BASH = shutil.which("git") or "", shutil.which("bash") or ""
SCRIPT = Path(__file__).resolve().parents[2] / "scripts"
pytestmark = pytest.mark.skipif(
    not (SCRIPT / "permessi.sh").exists() or not GIT or not shutil.which("flock"),
    reason="needs the repository's scripts, git and flock",
)


def _git(cartella, *argomenti):
    subprocess.run(  # noqa: S603  # fixed arguments, a repository made by the test
        [GIT, "-c", "user.name=Prova", "-c", "user.email=prova@example.invalid", *argomenti],
        cwd=cartella,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def server(tmp_path):
    """At v2.0.0, with v1.0.0 before and v3.0.0 after it."""
    app = tmp_path / "app"
    (app / "scripts").mkdir(parents=True)
    (app / "aggiornamenti").mkdir()
    for nome in ("esegui-aggiornamento.sh", "permessi.sh"):
        shutil.copy(SCRIPT / nome, app / "scripts" / nome)
    aggiorna = app / "scripts" / "aggiorna.sh"
    aggiorna.write_text('#!/usr/bin/env bash\necho "$*" >> chiamate\n')
    aggiorna.chmod(0o755)
    (app / ".env").write_text("SEGRETO=inventato\n")
    _git(app, "init", "-q")
    _git(app, "add", "scripts")
    for versione in ("v1.0.0", "v2.0.0", "v3.0.0"):
        _git(app, "commit", "-q", "--allow-empty", "-m", versione)
        _git(app, "tag", versione)
    _git(app, "checkout", "-q", "v2.0.0")
    return app


def _lancia(app, script, *argomenti, compose="true compose"):
    return subprocess.run(  # noqa: S603  # our own script
        [BASH, f"scripts/{script}", *argomenti],
        cwd=app,
        env={**os.environ, "COMPOSE": compose},
        capture_output=True,
        text=True,
        timeout=60,
    )


def _richiesta(app, versione):
    (app / "aggiornamenti" / "richiesta.json").write_text(
        json.dumps({"id": 7, "versione": versione})
    )


def _chiamate(app):
    file = app / "chiamate"
    return file.read_text() if file.exists() else ""


def test_una_versione_piu_nuova_parte(server):
    _richiesta(server, "v3.0.0")
    _lancia(server, "esegui-aggiornamento.sh")
    assert "v3.0.0" in _chiamate(server)
    assert list((server / "registri").glob("aggiornamento-7-*.log"))


def test_una_versione_piu_vecchia_e_rifiutata(server):
    _richiesta(server, "v1.0.0")
    assert _lancia(server, "esegui-aggiornamento.sh").returncode == 1
    assert _chiamate(server) == ""
    stato = json.loads((server / "aggiornamenti" / "stato.json").read_text())
    assert stato["esito"] == "non_riuscito" and "più vecchia" in stato["messaggio"]
    assert not (server / "aggiornamenti" / "in-corso.json").exists()


@pytest.mark.parametrize("nome", ["richiesta.json", "in-corso.json", ".blocco", "log"])
def test_i_collegamenti_nella_cartella_condivisa_non_si_seguono(server, nome):
    if nome != "richiesta.json":
        _richiesta(server, "v3.0.0")
    (server / "aggiornamenti" / nome).symlink_to("../.env")
    _lancia(server, "esegui-aggiornamento.sh")
    assert (server / ".env").read_text() == "SEGRETO=inventato\n"
    if nome in ("richiesta.json", "in-corso.json"):
        assert _chiamate(server) == ""


def _permessi(percorso):
    return stat.S_IMODE(percorso.stat().st_mode)


def test_i_permessi_si_stringono_solo_quando_l_app_e_nel_gruppo(server, tmp_path):
    gruppo = server.stat().st_gid
    (server / "secrets").mkdir(mode=0o755)
    (server / "secrets" / "drive.json").write_text("{}")
    (server / "secrets" / "drive.json").chmod(0o644)
    # The app is in the group only after the containers are created again.
    compose = tmp_path / "compose"
    compose.write_text(
        f'#!/usr/bin/env bash\ncase "$*" in\n"up -d") touch {tmp_path}/su ;;\n'
        f'*"id -G") [[ -e {tmp_path}/su ]] && echo "999 {gruppo}" || echo 999 ;;\nesac\n'
    )
    compose.chmod(0o755)

    _lancia(server, "permessi.sh", "--prepara", compose=str(compose))
    assert f"QDC_GRUPPO={gruppo}" in (server / ".env").read_text().splitlines()
    assert _permessi(server / "secrets" / "drive.json") == 0o644

    for _ in range(2):
        assert _lancia(server, "permessi.sh", compose=str(compose)).returncode == 0
    assert _permessi(server / "aggiornamenti") == 0o2770
    assert _permessi(server / "secrets") == 0o750
    assert _permessi(server / "secrets" / "drive.json") == 0o640
    assert (server / ".env").read_text() == f"SEGRETO=inventato\nQDC_GRUPPO={gruppo}\n"


def test_se_l_app_non_entra_nel_gruppo_i_permessi_restano(server):
    prima = _permessi(server / "aggiornamenti")
    assert _lancia(server, "permessi.sh", compose="true compose").returncode == 1
    assert _permessi(server / "aggiornamenti") == prima
