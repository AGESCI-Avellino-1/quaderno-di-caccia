"""Roles end with the membership they come from, whoever closes it (DEC-591)."""

from datetime import date, timedelta
from importlib import import_module

import pytest
from django.apps import apps as registro

from apps.anagrafica.models import Appartenenza, Persona, RuoloAppartenenza
from apps.importazione.buonastrada import leggi_ricerca_soci
from apps.importazione.servizi import anteprima, applica
from apps.organizzazione.models import Gruppo, Incarico, RuoloIncarico, TipoUnita, Unita
from apps.permessi import policy
from tests.conftest import INIZIO_ANNO, crea_capo, crea_persona, nato_anni_fa
from tests.export_sintetico import costruisci_csv, righe_standard

pytestmark = pytest.mark.django_db
OGGI = date.today()
IERI = OGGI - timedelta(days=1)


def _risultato(righe):
    return leggi_ricerca_soci(costruisci_csv(righe), oggi=OGGI)


def _incarico(persona, ruolo, **dove):
    dove.setdefault("data_inizio", IERI)
    return Incarico.objects.create(persona=persona, ruolo=ruolo, **dove)


@pytest.fixture
def clan(gruppo):
    return Unita.objects.create(
        gruppo=gruppo, tipo=TipoUnita.CLAN_FUOCO, nome="Clan", codice_unita="T", progressivo=9
    )


@pytest.fixture
def rover(clan):
    persona = crea_persona("Remo", "Rover", "rover@example.invalid", data_nascita=nato_anni_fa(19))
    Appartenenza.objects.create(
        persona=persona, unita=clan, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    return persona


def test_l_import_chiude_gli_incarichi_e_l_anteprima_lo_dice():
    applica(_risultato(righe_standard()), oggi=OGGI)
    laura = Persona.objects.get(codice_socio="9000004")
    reparto = Unita.objects.get(codice_unita="N", progressivo=1)
    capogruppo = _incarico(laura, RuoloIncarico.CAPOGRUPPO, gruppo=Gruppo.objects.get())
    unita = _incarico(laura, RuoloIncarico.CAPO_UNITA, unita=reparto)
    righe = righe_standard()
    righe[3]["CODICE STATUS SOCIO"] = "D"

    previsto = anteprima(_risultato(righe), oggi=OGGI)
    assert previsto.incarichi_chiusi == [
        f"{laura} — Capogruppo",
        f"{laura} — Capo unità, {reparto}",
    ]
    capogruppo.refresh_from_db()
    assert capogruppo.data_fine is None  # the preview writes nothing

    assert applica(_risultato(righe), oggi=OGGI).come_dict() == previsto.come_dict()
    for incarico in (capogruppo, unita):
        incarico.refresh_from_db()
        assert incarico.data_fine == OGGI
    # The same file again closes nothing else.
    assert applica(_risultato(righe), oggi=OGGI).incarichi_chiusi == []


def test_un_import_senza_uscite_non_tocca_gli_incarichi():
    applica(_risultato(righe_standard()), oggi=OGGI)
    laura = Persona.objects.get(codice_socio="9000004")
    incarico = _incarico(laura, RuoloIncarico.CAPOGRUPPO, gruppo=Gruppo.objects.get())
    assert applica(_risultato(righe_standard()), oggi=OGGI).incarichi_chiusi == []
    incarico.refresh_from_db()
    assert incarico.data_fine is None


def test_chiusura_a_mano_dell_appartenenza(
    capo, capogruppo, reparto, django_capture_on_commit_callbacks
):
    """As the Django admin does: the membership is saved and nothing else."""
    appartenenza = capo.appartenenze.get()
    appartenenza.data_fine = OGGI - timedelta(days=3)
    with django_capture_on_commit_callbacks(execute=True):
        appartenenza.save()
    incarico = capo.incarichi.get()
    assert incarico.data_fine == OGGI - timedelta(days=3)  # the same day
    assert not policy.e_staff(capo.utente, reparto)
    assert capogruppo.incarichi.get().data_fine is None  # somebody else's


def test_appartenenza_tolta_del_tutto(coca, gruppo, django_capture_on_commit_callbacks):
    """The entrance into the Co.Ca. undone deletes the membership."""
    persona = crea_capo("Nadia", "Nuova", "nadia@example.invalid")
    vecchio = _incarico(persona, RuoloIncarico.TESORIERE_GRUPPO, gruppo=gruppo)
    futuro = _incarico(
        persona,
        RuoloIncarico.DELEGATO_CENSIMENTI,
        gruppo=gruppo,
        data_inizio=OGGI + timedelta(days=9),
    )
    with django_capture_on_commit_callbacks(execute=True):
        persona.appartenenze.get().delete()
    vecchio.refresh_from_db()
    assert vecchio.data_fine == OGGI
    assert not Incarico.objects.filter(pk=futuro.pk).exists()  # never took effect


def test_chi_resta_capo_tiene_gli_incarichi(capo, coca, django_capture_on_commit_callbacks):
    vecchia = capo.appartenenze.get()
    Appartenenza.objects.create(
        persona=capo, unita=coca, ruolo=RuoloAppartenenza.CAPO, data_inizio=OGGI
    )
    vecchia.data_fine = OGGI
    with django_capture_on_commit_callbacks(execute=True):
        vecchia.save()
    assert capo.incarichi.get().data_fine is None


def test_tesoriere_rover_finisce_uscendo_dal_clan(rover, clan, django_capture_on_commit_callbacks):
    incarico = _incarico(rover, RuoloIncarico.TESORIERE_UNITA, unita=clan)
    appartenenza = rover.appartenenze.get()
    with django_capture_on_commit_callbacks(execute=True):
        appartenenza.save()  # still in
    incarico.refresh_from_db()
    assert incarico.data_fine is None
    appartenenza.data_fine = OGGI
    with django_capture_on_commit_callbacks(execute=True):
        appartenenza.save()
    incarico.refresh_from_db()
    assert incarico.data_fine == OGGI


def test_ruoli_di_squadriglia_finiscono_uscendo_dal_reparto(
    csq, django_capture_on_commit_callbacks
):
    appartenenza = csq.appartenenze.get()
    appartenenza.data_fine = OGGI
    with django_capture_on_commit_callbacks(execute=True):
        appartenenza.save()
    assert not Incarico.objects.attivi().filter(persona=csq).exists()


def test_la_migrazione_chiude_solo_chi_non_e_piu_capo(capo, capogruppo, csq, rover, clan, gruppo):
    migrazione = import_module(
        "apps.organizzazione.migrations.0037_chiudi_incarichi_di_chi_non_e_piu_capo"
    )
    tesoriere = _incarico(rover, RuoloIncarico.TESORIERE_UNITA, unita=clan)
    # They were a capo once, and today a rover: the treasury of the clan is still theirs.
    Appartenenza.objects.create(
        persona=rover,
        unita=capo.appartenenze.get().unita,
        ruolo=RuoloAppartenenza.CAPO,
        data_inizio=date(2015, 10, 1),
        data_fine=date(2016, 10, 1),
    )
    fine = OGGI - timedelta(days=40)
    capo.appartenenze.update(data_inizio=date(2020, 10, 1), data_fine=fine)
    capo.incarichi.update(data_inizio=date(2020, 10, 1))
    dopo = _incarico(capo, RuoloIncarico.TESORIERE_GRUPPO, gruppo=gruppo)

    migrazione.chiudi(registro, None)

    assert capo.incarichi.get(ruolo=RuoloIncarico.CAPO_UNITA).data_fine == fine
    dopo.refresh_from_db()
    assert dopo.data_fine == dopo.data_inizio + timedelta(days=1)
    assert capogruppo.incarichi.get().data_fine is None
    assert csq.incarichi.get().data_fine is None
    tesoriere.refresh_from_db()
    assert tesoriere.data_fine is None
