"""scripts/aggiorna.sh and backup-db.sh, with a fake compose and engine in a repository of their
own: what they leave behind when something goes wrong (DEC-292, DEC-425, DEC-569)."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

GIT = shutil.which("git") or ""
SCRIPT = Path(__file__).resolve().parents[2] / "scripts"
pytestmark = pytest.mark.skipif(
    not (SCRIPT / "aggiorna.sh").exists() or not GIT,
    reason="needs the repository's scripts and git",
)

# The maintenance is a file; `guasto` says what fails.
COMPOSE = """#!/usr/bin/env bash
cd "$QDC_PROVA"
guasto="$(cat guasto 2>/dev/null)"
echo "$*" >> chiamate
case "$*" in
  "exec -T web python manage.py manutenzione attiva") echo si > manutenzione ;;
  "exec -T web python manage.py manutenzione disattiva") rm -f manutenzione ;;
  "exec -T web python manage.py manutenzione")
    [[ -e manutenzione ]] && echo attiva || echo "non attiva" ;;
  "exec -T web python -c "*) [[ "$guasto" != avvio* || ! -e avviata ]] ;;
  "exec -T web tar "*)
    printf media
    if [[ "$guasto" == backup* ]]; then
      # The disk is full: git cannot write either.
      [[ "$guasto" == backup-e-git ]] && touch app/.git/index.lock
      exit 1
    fi ;;
  "exec -T db sh -c pg_dump"*) echo dump ;;
  "exec -T db "*) [[ "$guasto" == avvio-database && -e avviata ]] && echo nuova; echo vecchia ;;
  build) [[ "$guasto" != build ]] ;;
  "up -d") touch avviata ;;
esac
"""


def _git(cartella, *argomenti):
    subprocess.run(  # noqa: S603  # fixed arguments, a repository made by the test
        [GIT, "-c", "user.name=Prova", "-c", "user.email=prova@example.invalid", *argomenti],
        cwd=cartella,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def server(tmp_path):
    app = tmp_path / "app"
    (app / "scripts").mkdir(parents=True)
    for nome in ("aggiorna.sh", "backup-db.sh"):
        shutil.copy(SCRIPT / nome, app / "scripts" / nome)
    (app / ".gitignore").write_text("backups/\n")
    _git(app, "init", "-q")
    for versione in ("v1.0.0", "v1.1.0"):
        (app / "versione").write_text(versione)
        _git(app, "add", "-A")
        _git(app, "commit", "-q", "-m", versione)
        _git(app, "tag", versione)
    _git(tmp_path, "clone", "-q", "--bare", "app", "origine.git")
    _git(app, "remote", "add", "origin", str(tmp_path / "origine.git"))
    _git(app, "checkout", "-q", "v1.0.0")

    comandi = tmp_path / "comandi"
    comandi.mkdir()
    for nome, testo in {
        "compose": COMPOSE,
        "motore": "#!/bin/sh\nexit 1\n",
        "sleep": "#!/bin/sh\n",
    }.items():
        (comandi / nome).write_text(testo)
        (comandi / nome).chmod(0o755)

    class Server:
        cartella = tmp_path

        def comando(self, nome, testo):
            (comandi / nome).write_text(testo)
            (comandi / nome).chmod(0o755)

        def lancia(self, script, *argomenti, guasto=""):
            (tmp_path / "guasto").write_text(guasto)
            return subprocess.run(  # noqa: S603  # the repository's own scripts
                [app / "scripts" / script, *argomenti],
                env={
                    **os.environ,
                    "PATH": f"{comandi}:{os.environ['PATH']}",
                    "COMPOSE": str(comandi / "compose"),
                    "QDC_MOTORE": str(comandi / "motore"),
                    "QDC_PROVA": str(tmp_path),
                },
                capture_output=True,
                text=True,
                timeout=60,
            )

        def aggiorna(self, guasto=""):
            return self.lancia(
                "aggiorna.sh", "--si", "--servizio", "qdc-di-prova", "v1.1.0", guasto=guasto
            )

        @property
        def in_manutenzione(self):
            return (tmp_path / "manutenzione").exists()

        @property
        def avviata(self):
            return (tmp_path / "avviata").exists()

        @property
        def versione(self):
            return (app / "versione").read_text()

        @property
        def backup(self):
            return sorted(f.name for f in (app / "backups").iterdir())

    return Server()


def test_aggiornamento_riuscito(server):
    esito = server.aggiorna()
    assert esito.returncode == 0, esito.stderr
    assert server.versione == "v1.1.0"
    assert server.avviata and not server.in_manutenzione
    assert [n.split(".", 1)[1] for n in server.backup] == ["media.tar.gz", "sql.gz"]


@pytest.mark.parametrize("guasto", ["backup", "backup-e-git"])
def test_backup_non_riuscito_toglie_la_manutenzione(server, guasto):
    esito = server.aggiorna(guasto)
    assert esito.returncode == 1
    assert "Il backup non è riuscito" in esito.stderr
    assert not server.avviata and not server.in_manutenzione
    assert server.backup == []
    if guasto == "backup":
        assert server.versione == "v1.0.0"
    else:
        assert "git checkout --force v1.0.0" in esito.stderr


def test_manutenzione_che_c_era_gia_resta(server):
    (server.cartella / "manutenzione").touch()
    assert server.aggiorna("backup").returncode == 1
    assert server.in_manutenzione


def test_costruzione_non_riuscita(server):
    assert server.aggiorna("build").returncode == 1
    assert server.versione == "v1.0.0"
    assert "manutenzione attiva" not in (server.cartella / "chiamate").read_text()


@pytest.mark.parametrize(
    ("nome", "finto", "atteso"),
    [
        (
            "fallocate",
            "#!/bin/sh\necho 'fallocate failed: Disk quota exceeded' >&2\nexit 1\n",
            "quota",
        ),
        ("df", "#!/bin/sh\necho testata\necho disco 100 90 10 90% /\n", "ce ne sono 10"),
    ],
)
def test_senza_spazio_non_tocca_l_app(server, nome, finto, atteso):
    server.comando(nome, finto)
    esito = server.aggiorna()
    assert esito.returncode == 1
    assert "Spazio insufficiente" in esito.stderr and atteso in esito.stderr
    assert server.versione == "v1.0.0"
    chiamate = server.cartella / "chiamate"
    assert not chiamate.exists() or "build" not in chiamate.read_text().split("\n")
    assert not server.avviata and not server.in_manutenzione


def test_spazio_che_il_disco_non_sa_riservare(server):
    server.comando(
        "fallocate", "#!/bin/sh\necho 'fallocate failed: Operation not supported' >&2\nexit 1\n"
    )
    assert server.aggiorna().returncode == 0


def test_versione_nuova_che_non_risponde(server):
    # The version of before does not answer either here: the maintenance stays.
    esito = server.aggiorna("avvio-database")
    assert esito.returncode == 1
    assert "ha già cambiato il database" in esito.stdout
    assert server.versione == "v1.0.0"
    assert server.in_manutenzione


def test_backup_a_meta_non_resta(server):
    assert server.lancia("backup-db.sh", guasto="backup").returncode != 0
    assert server.backup == []
    esito = server.lancia("backup-db.sh")
    assert esito.returncode == 0
    assert len(server.backup) == 2 and esito.stdout.count("Backup: ") == 2


def test_le_sessioni_aperte_restano_fuori_dal_backup():
    testo = (SCRIPT / "backup-db.sh").read_text()
    assert "--exclude-table-data=django_session" in testo
