from datetime import date

import pytest
from django.core.exceptions import ValidationError

from apps.accounts.models import Invito, MetodoVerificaGenitore
from apps.anagrafica.models import Appartenenza
from apps.organizzazione.models import Composizione, Incarico, RuoloIncarico, TipoUnita, Unita
from apps.permessi import policy
from apps.permessi.policy import LivelloAccesso
from tests.conftest import INIZIO_ANNO, crea_capo

pytestmark = pytest.mark.django_db


def test_capo_vede_tutto(capo, ragazza, genitore):
    assert policy.e_capo(capo.utente)
    assert policy.livello_accesso(capo.utente, ragazza) == LivelloAccesso.COMPLETO
    assert policy.puo_vedere_dati_sensibili(capo.utente, ragazza)
    assert set(policy.persone_visibili(capo.utente)) >= {ragazza, genitore}


def test_ragazzo_vede_se_stesso(ragazza, capo):
    assert policy.livello_accesso(ragazza.utente, ragazza) == LivelloAccesso.PROPRIO
    assert policy.livello_accesso(ragazza.utente, capo) == LivelloAccesso.NESSUNO
    # A minor does not see their own health data directly (the parent does).
    assert not policy.puo_vedere_dati_sensibili(ragazza.utente, ragazza)


def test_genitore_vede_il_figlio(genitore, ragazza, capo):
    assert policy.livello_accesso(genitore.utente, ragazza) == LivelloAccesso.TUTORE
    assert policy.puo_vedere_dati_sensibili(genitore.utente, ragazza)
    assert list(policy.persone_visibili(genitore.utente).order_by("pk")) == sorted(
        [genitore, ragazza], key=lambda p: p.pk
    )
    assert policy.livello_accesso(genitore.utente, capo) == LivelloAccesso.NESSUNO


def test_genitore_senza_responsabilita_non_vede(genitore, ragazza):
    genitore.tutele.update(responsabilita_genitoriale=False)
    assert policy.livello_accesso(genitore.utente, ragazza) == LivelloAccesso.NESSUNO


def test_csq_vede_la_squadriglia_senza_dati_sensibili(csq, ragazza):
    assert policy.livello_accesso(csq.utente, ragazza) == LivelloAccesso.SQUADRIGLIA
    assert not policy.puo_vedere_dati_sensibili(csq.utente, ragazza)


def test_estraneo_non_vede_nulla(estraneo, ragazza):
    assert policy.livello_accesso(estraneo.utente, ragazza) == LivelloAccesso.NESSUNO
    assert list(policy.persone_visibili(estraneo.utente)) == [estraneo]


def test_amministratore_tecnico_non_vede_dati_educativi(db, ragazza):
    from apps.accounts.models import User

    admin = User.objects.create_user(email="admin@example.invalid", amministratore_tecnico=True)
    assert policy.e_amministratore(admin)
    assert policy.puo_importare(admin)
    assert policy.livello_accesso(admin, ragazza) == LivelloAccesso.NESSUNO


def test_manutenzione_e_sblocchi_solo_per_l_amministratore_tecnico(
    capo, capogruppo, csq, ragazza, genitore, estraneo
):
    from apps.accounts.models import User

    admin = User.objects.create_user(email="admin@example.invalid", amministratore_tecnico=True)
    assert policy.puo_gestire_manutenzione(admin) and policy.puo_sbloccare_accessi(admin)
    for chi in (capo, capogruppo, csq, ragazza, genitore, estraneo):
        assert not policy.puo_gestire_manutenzione(chi.utente)
        assert not policy.puo_sbloccare_accessi(chi.utente)


def test_capo_che_lascia_il_servizio_perde_l_accesso(capo, ragazza):
    Appartenenza.objects.filter(persona=capo).update(data_fine=date.today())
    assert policy.livello_accesso(capo.utente, ragazza) == LivelloAccesso.NESSUNO


def test_importazione_riservata(capogruppo, capo):
    assert policy.puo_importare(capogruppo.utente)
    assert not policy.puo_importare(capo.utente)


def test_inviti(capo, capogruppo, ragazza, genitore, estraneo):
    assert policy.puo_invitare(capogruppo.utente, estraneo)
    assert policy.puo_invitare(capo.utente, ragazza)  # capo unità of her unit
    assert policy.puo_invitare(capo.utente, genitore)  # parent of a member of that unit
    assert not policy.puo_invitare(capo.utente, estraneo)
    assert not policy.puo_invitare(ragazza.utente, estraneo)


def test_diarchia_capogruppo_massimo_due(gruppo, capogruppo):
    secondo = crea_capo("Carla", "Due")
    Incarico.objects.create(
        persona=secondo, ruolo=RuoloIncarico.CAPOGRUPPO, gruppo=gruppo, data_inizio=INIZIO_ANNO
    )
    terzo = Incarico(
        persona=crea_capo("Dario", "Tre"),
        ruolo=RuoloIncarico.CAPOGRUPPO,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    with pytest.raises(ValidationError, match="al massimo 2"):
        terzo.full_clean()


def test_unita_monosessuale_un_solo_capo_unita(gruppo, coca):
    reparto_f = Unita.objects.create(
        gruppo=gruppo, nome="Rep F", tipo=TipoUnita.REPARTO, composizione=Composizione.FEMMINILE
    )
    Incarico.objects.create(
        persona=crea_capo("E", "Uno"), ruolo=RuoloIncarico.CAPO_UNITA, unita=reparto_f
    )
    secondo = Incarico(
        persona=crea_capo("F", "Due"), ruolo=RuoloIncarico.CAPO_UNITA, unita=reparto_f
    )
    with pytest.raises(ValidationError, match="al massimo 1"):
        secondo.full_clean()


def test_invito_sotto_14_anni_richiede_consenso_del_genitore(ragazza, genitore):
    invito = Invito(email="giulia@example.invalid", persona=ragazza)
    with pytest.raises(ValidationError):
        invito.full_clean()
    invito.consenso_genitore_da = genitore
    invito.consenso_genitore_il = invito.scadenza
    invito.consenso_genitore_metodo = MetodoVerificaGenitore.ACCOUNT_GENITORE
    invito.full_clean()


def test_consenso_da_chi_non_e_genitore_rifiutato(ragazza, estraneo):
    invito = Invito(
        email="giulia@example.invalid",
        persona=ragazza,
        consenso_genitore_da=estraneo,
        consenso_genitore_metodo=MetodoVerificaGenitore.IN_PRESENZA,
    )
    invito.consenso_genitore_il = invito.scadenza
    with pytest.raises(ValidationError):
        invito.full_clean()


def test_pubblicare_avvisi(capo, capogruppo, csq, ragazza, genitore, estraneo, reparto):
    """DEC-218: the unit staff for their unit, the capigruppo for everything."""
    u = lambda p: p.utente  # noqa: E731
    assert policy.puo_pubblicare_avviso(u(capo), reparto)
    assert not policy.puo_pubblicare_avviso(u(capo), None)
    assert policy.puo_pubblicare_avviso(u(capogruppo), None)
    for chi in (csq, ragazza, genitore, estraneo):
        assert not policy.puo_pubblicare_avviso(u(chi), reparto)


def test_estratto_conto(capo, capogruppo, csq, ragazza, genitore, estraneo):
    """DEC-221, DEC-224: the group treasurer and the capigruppo; cards the capigruppo."""
    assert policy.puo_gestire_estratto_conto(capogruppo.utente)
    assert policy.puo_configurare_carte(capogruppo.utente)
    for chi in (capo, csq, ragazza, genitore, estraneo):
        assert not policy.puo_gestire_estratto_conto(chi.utente)
        assert not policy.puo_configurare_carte(chi.utente)


# --- Linked units: one staff for every permission (DEC-279) ---------------------------------


def test_staff_delle_unita_collegate_congiunto(capo, ragazza, reparto, gruppo, estraneo):
    from apps.organizzazione.servizi import collega

    parallelo = Unita.objects.create(
        gruppo=gruppo, nome="Parallelo", tipo=TipoUnita.REPARTO, composizione=Composizione.MASCHILE
    )
    altro = crea_capo("Piero", "Parallelo", "parallelo@example.invalid")
    Incarico.objects.create(
        persona=altro, ruolo=RuoloIncarico.STAFF, unita=parallelo, data_inizio=INIZIO_ANNO
    )
    permessi = (
        lambda u: policy.e_staff(u, reparto),
        lambda u: policy.puo_modificare_sanitarie(u, ragazza),
        lambda u: policy.puo_gestire_squadriglie(u, reparto),
        lambda u: policy.puo_impersonare(u, ragazza.utente),
        lambda u: reparto in policy.unita_da_approvare(u),
    )
    assert not any(p(altro.utente) for p in permessi)
    collega(parallelo, reparto)
    assert all(p(altro.utente) for p in permessi)
    # And the other way round: the reparto's capo unità for the parallel unit.
    assert policy.e_capo_unita(capo.utente, parallelo)
    assert not policy.e_staff(estraneo.utente, reparto)
    collega(parallelo, None)
    assert not any(p(altro.utente) for p in permessi)


def test_invita_nel_gruppo(capo, capogruppo, csq, ragazza, genitore, estraneo):
    """DEC-304: anyone with an account shares the waiting list; the capigruppo write the
    flyer's text."""
    for chi in (capo, capogruppo, csq, ragazza, genitore, estraneo):
        assert policy.puo_condividere_lista_attesa(chi.utente)
    assert not policy.puo_condividere_lista_attesa(None)
    assert policy.puo_modificare_volantino_attesa(capogruppo.utente)
    for chi in (capo, csq, ragazza, genitore, estraneo):
        assert not policy.puo_modificare_volantino_attesa(chi.utente)


def test_chi_scrive_il_codice_socio_vero(
    capo, capogruppo, csq, ragazza, genitore, estraneo, gruppo
):
    """DEC-443: the capigruppo and the group's AE, for whoever still has a provisional code
    or one written by hand; never once BuonaStrada brought it."""
    from django.utils import timezone

    ragazza.codice_socio = "9000000042"  # provisional
    ragazza.save()
    for chi in (capo, csq, ragazza, genitore, estraneo):
        assert not policy.puo_scrivere_codice_socio(chi.utente, ragazza)
    assert policy.puo_scrivere_codice_socio(capogruppo.utente, ragazza)
    ae = crea_capo("Don", "Assistente", "ae@example.invalid")
    Incarico.objects.create(
        persona=ae, ruolo=RuoloIncarico.AE_GRUPPO, gruppo=gruppo, data_inizio=INIZIO_ANNO
    )
    assert policy.puo_scrivere_codice_socio(ae.utente, ragazza)
    ragazza.codice_socio = "1234567"  # written by hand: still correctable
    ragazza.codice_socio_a_mano_il = timezone.now()
    ragazza.save()
    assert policy.puo_scrivere_codice_socio(capogruppo.utente, ragazza)
    ragazza.codice_socio_a_mano_il = None  # confirmed by the import
    ragazza.save()
    assert not policy.puo_scrivere_codice_socio(capogruppo.utente, ragazza)


def test_tabella_partecipanti_di_un_evento(
    reparto, capo, capogruppo, csq, ragazza, genitore, estraneo
):
    """Soci and capi with their fees (DEC-452): who manages the event and the capigruppo."""
    from datetime import datetime, time
    from zoneinfo import ZoneInfo

    from apps.eventi import servizi
    from apps.eventi.models import Evento, Livello, TipoEvento

    giorno = datetime.combine(date(2026, 3, 14), time(9), ZoneInfo("Europe/Rome"))
    evento = servizi.crea(
        Evento(
            titolo="Uscita",
            tipo=TipoEvento.USCITA,
            livello=Livello.UNITA,
            inizio=giorno,
            fine=giorno,
        ),
        [reparto],
        capo.utente,
    )
    altrove = crea_capo("Ugo", "Altrove", "ugo@example.invalid")
    assert policy.puo_vedere_tabella_partecipanti(capo.utente, evento)
    assert policy.puo_vedere_tabella_partecipanti(capogruppo.utente, evento)
    for chi in (altrove, csq, ragazza, genitore, estraneo):
        assert not policy.puo_vedere_tabella_partecipanti(chi.utente, evento)


def test_scadenza_della_privacy(capo, capogruppo, csq, ragazza, genitore, estraneo):
    """The year's privacy deadline (DEC-455): the capigruppo only."""
    assert policy.puo_fissare_scadenza_privacy(capogruppo.utente)
    for chi in (capo, csq, ragazza, genitore, estraneo):
        assert not policy.puo_fissare_scadenza_privacy(chi.utente)


def test_censimento_capigruppo_e_delegato(
    capo, capogruppo, csq, ragazza, genitore, estraneo, gruppo
):
    """The census table (DEC-458): the capigruppo and the census delegate, a capo."""
    delegato = crea_capo("Dario", "Delegato", "delegato@example.invalid")
    Incarico.objects.create(
        persona=delegato,
        ruolo=RuoloIncarico.DELEGATO_CENSIMENTI,
        gruppo=gruppo,
        data_inizio=INIZIO_ANNO,
    )
    for chi in (capogruppo, delegato):
        assert policy.puo_gestire_censimento(chi.utente)
    for chi in (capo, csq, ragazza, genitore, estraneo):
        assert not policy.puo_gestire_censimento(chi.utente)


def test_quote_esterne_solo_tesorieri_e_capigruppo(
    capogruppo, capo, csq, ragazza, genitore, estraneo
):
    # DEC-461: the names of people not in the registry stay with who keeps the group's fees.
    assert policy.puo_gestire_quote_esterne(capogruppo.utente)
    for chi in (capo, csq, ragazza, genitore, estraneo):
        assert not policy.puo_gestire_quote_esterne(chi.utente), chi


def test_ordini_scoutshop(capogruppo, capo, csq, ragazza, genitore, estraneo, reparto):
    # DEC-485: parents for their minor children, adults for themselves, never a minor; the
    # unit's staff and the capigruppo handle the requests and keep the catalog.
    assert policy.puo_chiedere_shop(genitore.utente, ragazza)
    assert policy.puo_chiedere_shop(capo.utente, capo)
    for chi in (ragazza, csq, capo, estraneo, capogruppo):
        assert not policy.puo_chiedere_shop(chi.utente, ragazza), chi
    assert policy.unita_shop(capogruppo.utente) is None
    assert policy.puo_gestire_shop(capo.utente, reparto.pk)
    assert policy.puo_aggiornare_catalogo_shop(capo.utente)
    for chi in (csq, ragazza, genitore, estraneo):
        assert not policy.puo_gestire_shop(chi.utente, reparto.pk), chi
        assert not policy.puo_aggiornare_catalogo_shop(chi.utente), chi


def test_scoutshop_unita_e_kit(capogruppo, capo, csq, ragazza, genitore, estraneo, reparto):
    # DEC-497, DEC-498: the unit's staff asks and prepares kits for its unit; the group's own
    # requests and the kits of a branch or of the group are the capigruppo's.
    for funzione in (policy.puo_chiedere_per_unita_shop, policy.puo_gestire_kit_shop):
        assert funzione(capo.utente, reparto.pk)
        assert not funzione(capo.utente, None)
        assert funzione(capogruppo.utente, reparto.pk)
        assert funzione(capogruppo.utente, None)
        for chi in (csq, ragazza, genitore, estraneo):
            assert not funzione(chi.utente, reparto.pk), chi
            assert not funzione(chi.utente, None), chi


def test_chiudere_lo_scoutshop(capogruppo, capo, csq, ragazza, genitore, estraneo):
    # DEC-504: who manages the ScoutShop closes and reopens it.
    assert policy.puo_chiudere_shop(capo.utente)
    assert policy.puo_chiudere_shop(capogruppo.utente)
    for chi in (csq, ragazza, genitore, estraneo):
        assert not policy.puo_chiudere_shop(chi.utente), chi


def test_chi_propone_specialita_e_brevetti(
    capo, capogruppo, csq, ragazza, genitore, estraneo, reparto, squadriglia
):
    """DEC-524: the E/G their own, the CSQ those of the patrol (never the VCSQ); the staff
    records directly, parents and others never."""
    from apps.accounts.models import User
    from apps.anagrafica.models import AppartenenzaSquadriglia, RuoloAppartenenza
    from tests.conftest import crea_persona, nato_anni_fa

    vice = crea_persona("Vera", "Vice", "vice@example.invalid", data_nascita=nato_anni_fa(14))
    Appartenenza.objects.create(
        persona=vice, unita=reparto, ruolo=RuoloAppartenenza.RAGAZZO, data_inizio=INIZIO_ANNO
    )
    AppartenenzaSquadriglia.objects.create(
        persona=vice, squadriglia=squadriglia, data_inizio=INIZIO_ANNO
    )
    Incarico.objects.create(
        persona=vice, ruolo=RuoloIncarico.VCSQ, squadriglia=squadriglia, data_inizio=INIZIO_ANNO
    )
    assert policy.puo_proporre_competenza(ragazza.utente, ragazza)
    assert policy.puo_proporre_competenza(csq.utente, ragazza)
    assert not policy.puo_proporre_competenza(vice.utente, ragazza)
    assert not policy.puo_proporre_competenza(ragazza.utente, csq)
    assert not policy.puo_proporre_competenza(estraneo.utente, ragazza)
    assert not policy.puo_proporre_competenza(capogruppo.utente, ragazza)
    genitore.utente = User.objects.create_user(
        email="lucia@example.invalid", password="x"
    )  # noqa: S106
    genitore.save()
    assert not policy.puo_proporre_competenza(genitore.utente, ragazza)
    # The staff does not propose: it records (and confirms).
    assert policy.puo_gestire_progressione(capo.utente, ragazza)


def test_casse_di_un_evento_con_persone_scelte(capo, capogruppo, csq, ragazza, genitore, estraneo):
    """DEC-531: the staff's units, every unit for the capigruppo, nobody else."""
    from apps.organizzazione.models import Unita

    tutte = set(Unita.objects.filter(attiva=True).values_list("pk", flat=True))
    assert set(policy.unita_cassa_sceglibili(capogruppo.utente).values_list("pk", flat=True)) == (
        tutte
    )
    reparto = capo.incarichi.get().unita
    assert list(policy.unita_cassa_sceglibili(capo.utente)) == [reparto]
    for chi in (csq, ragazza, genitore, estraneo):
        assert not policy.unita_cassa_sceglibili(chi.utente).exists()


def test_schede_di_un_evento_con_persone_scelte(capo, capogruppo, csq, ragazza, genitore, estraneo):
    """DEC-531: who manages it prints the ragazzi's, the capigruppo also the capi's."""
    from datetime import timedelta

    from django.utils import timezone

    from apps.eventi.models import Evento

    evento = Evento.objects.create(
        titolo="Uscita",
        tipo="USCITA",
        livello="UNITA",
        cerchia="SCELTI",
        inizio=timezone.now() + timedelta(days=5),
        fine=timezone.now() + timedelta(days=6),
        creato_da=capo.utente,
    )
    altro = crea_capo("Altro", "Capo")
    persone = [ragazza, altro]
    # Five days before, only the ragazza's; a capogruppo always every form (DEC-593).
    assert policy.schede_stampabili(capo.utente, evento, persone) == [ragazza]
    assert policy.schede_stampabili(capogruppo.utente, evento, persone) == persone
    for chi in (csq, ragazza, genitore, estraneo):
        assert policy.schede_stampabili(chi.utente, evento, persone) == []


def test_eta_future_e_eta_delle_branche(capo, capogruppo, csq, ragazza, genitore, estraneo):
    """DEC-532: every capo sees the table, not one «in attesa»; the capigruppo and the technical
    administrator change the ages of the branches."""
    from apps.accounts.models import User

    for chi in (capo, capogruppo):
        assert policy.vede_eta_future(chi.utente)
    for chi in (csq, ragazza, genitore, estraneo):
        assert not policy.vede_eta_future(chi.utente)
        assert not policy.puo_modificare_eta_branche(chi.utente)
    assert not policy.puo_modificare_eta_branche(capo.utente)
    assert policy.puo_modificare_eta_branche(capogruppo.utente)
    admin = User.objects.create_user(email="admin@example.invalid", amministratore_tecnico=True)
    assert policy.puo_modificare_eta_branche(admin)
    assert not policy.vede_eta_future(admin)


def test_chi_prepara_le_iscrizioni_su_buonacaccia(
    capo, capogruppo, csq, ragazza, genitore, estraneo
):
    """DEC-565: every capo, whatever their role; not one «in attesa», nobody else."""
    senza_incarichi = crea_capo("Ivo", "Libero", "ivo@example.invalid")
    for chi in (capo, capogruppo, senza_incarichi):
        assert policy.puo_gestire_da_iscrivere(chi.utente), chi
    in_attesa = crea_capo("Nuovo", "Entrato", "nuovo@example.invalid")
    in_attesa.codice_socio = "9000000031"
    in_attesa.save()
    for chi in (in_attesa, csq, ragazza, genitore, estraneo):
        assert not policy.puo_gestire_da_iscrivere(chi.utente), chi
