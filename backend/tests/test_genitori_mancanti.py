"""A parent the export no longer has (DEC-579): asked, kept until someone chooses."""

from datetime import date

import pytest

from apps.accounts.models import User
from apps.anagrafica.models import Persona, RelazioneTutela, TipoTutela
from apps.core.models import FonteDato
from apps.importazione.buonastrada import leggi_ricerca_soci
from apps.importazione.servizi import APP, BUONASTRADA, anteprima, applica
from apps.permessi import policy
from tests.conftest import nato_anni_fa
from tests.export_sintetico import costruisci_csv, righe_standard

pytestmark = pytest.mark.django_db
OGGI = date.today()
MADRE = (
    "De Luca Anna Maria [C.F.DLCNMR82C41A509Z] - Nato/a a: AVELLINO (AV) - il: 01/03/1982 "
    "e-mail: anna.deluca@example.invalid Cellulare: 3330000002"
)
NONNA = (
    "Neri Pia [C.F.NREPIA50A41A509W] - Nato/a a: AVELLINO (AV) - il: 01/01/1950 "
    "e-mail: pia.neri@example.invalid Cellulare: 3330000020"
)


def _file(genitori=None, tipo="Unico genitore"):
    """The export; with `genitori`, those of Giulia only (her brother keeps both)."""
    righe = righe_standard()
    if genitori is not None:
        righe[0]["RESP.GENITORIALE TIPO"] = tipo
        righe[0]["RESP.GENITORIALE DATI"] = genitori
    return leggi_ricerca_soci(costruisci_csv(righe), oggi=OGGI)


def _applica(genitori=None, **scelte):
    return applica(_file(genitori), oggi=OGGI, **scelte)


@pytest.fixture
def famiglia():
    _applica()
    padre = Persona.objects.get(codice_fiscale="RSSMRA80A01A509K")
    padre.utente = User.objects.create_user(
        email="mario@example.invalid", password="x"
    )  # noqa: S106
    padre.save()
    return Persona.objects.get(codice_socio="9000001"), padre


def _chiave(famiglia) -> str:
    giulia, padre = famiglia
    return f"{giulia.pk}:genitore:{padre.pk}"


def test_si_chiede_e_senza_scelta_resta(famiglia):
    giulia, padre = famiglia
    [differenza] = anteprima(_file(MADRE), oggi=OGGI).differenze
    assert differenza.chiave == _chiave(famiglia)
    assert differenza.persona == str(giulia)
    assert (differenza.valore_app, differenza.valore_buonastrada) == (
        str(padre),
        "De Luca Anna Maria",
    )
    assert differenza.proposta == differenza.scelta == APP
    # Applied without choosing (the command line): kept, and asked again.
    assert len(_applica(MADRE).differenze) == 1
    assert policy.puo_vedere_sanitarie(padre.utente, giulia)
    assert len(_applica(MADRE).differenze) == 1


def test_togliere_toglie_solo_da_quel_figlio(famiglia):
    giulia, padre = famiglia
    giulia.telefono_squadriglia_da = padre
    giulia.save()
    luca = Persona.objects.get(codice_socio="9000002")
    _applica(MADRE, scelte={_chiave(famiglia): BUONASTRADA})
    giulia.refresh_from_db()
    assert giulia.telefono_squadriglia_da is None
    assert list(policy.tutelati(padre.utente)) == [luca]
    assert not policy.puo_vedere_sanitarie(padre.utente, giulia)
    assert _applica(MADRE).differenze == []
    # Back in BuonaStrada, back in the app.
    _applica()
    assert policy.tutelati(padre.utente).filter(pk=giulia.pk).exists()


def test_tenuto_non_si_chiede_piu_finche_l_export_non_cambia(famiglia):
    tieni = {_chiave(famiglia): APP}
    _applica(MADRE, scelte=tieni)
    assert _applica(MADRE).differenze == []
    altra = f"{MADRE}; {NONNA}"
    altri = anteprima(_file(altra), oggi=OGGI).differenze
    assert [d.chiave for d in altri] == [_chiave(famiglia)]
    # Found again and gone again: a new fact, asked again.
    _applica()
    assert len(_applica(MADRE).differenze) == 1


def test_genitore_aggiunto_nell_app(famiglia):
    giulia, _ = famiglia
    aggiunto = Persona.objects.create(nome="Pia", cognome="Aggiunta")
    RelazioneTutela.objects.create(
        tutore=aggiunto, minore=giulia, tipo=TipoTutela.GENITORE, fonte=FonteDato.APP
    )
    # BuonaStrada has no parents at all: only who came from there is asked for.
    chiesti = {d.valore_app for d in anteprima(_file(""), oggi=OGGI).differenze}
    assert chiesti == {"Rossi Mario", "De Luca Anna Maria"}
    # It has some, and not them.
    assert [d.valore_app for d in anteprima(_file(), oggi=OGGI).differenze] == ["Aggiunta Pia"]


def test_genitori_illeggibili_o_figlio_adulto_non_si_chiede(famiglia):
    giulia, _ = famiglia
    cf_sbagliato = MADRE.replace("DLCNMR82C41A509Z", "DLCNMR82C41A509ZZ")
    assert anteprima(_file(cf_sbagliato), oggi=OGGI).differenze == []
    adulta = righe_standard()
    adulta[0]["DATA NASCITA"] = nato_anni_fa(19).strftime("%d/%m/%Y")
    adulta[0]["RESP.GENITORIALE DATI"] = ""
    risultato = leggi_ricerca_soci(costruisci_csv(adulta), oggi=OGGI)
    assert anteprima(risultato, oggi=OGGI).differenze == []


def test_due_righe_dello_stesso_socio_una_domanda(famiglia):
    righe = righe_standard()
    righe[0]["RESP.GENITORIALE DATI"] = MADRE
    righe.append(dict(righe[0]))
    risultato = leggi_ricerca_soci(costruisci_csv(righe), oggi=OGGI)
    assert len(anteprima(risultato, oggi=OGGI).differenze) == 1
