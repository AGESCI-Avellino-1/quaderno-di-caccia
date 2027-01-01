"""Single source of truth for authorisation (DEC-09..DEC-20).

Views, API routers, exports and services MUST call these functions instead of
re-implementing access rules. Every new rule gets a test in tests/test_policy.py.
"""

from datetime import date
from enum import StrEnum

from django.db.models import Exists, Q, QuerySet
from django.utils import timezone

from apps.anagrafica.models import (
    CAMPI_BUONASTRADA,
    CAMPI_CONSENSO,
    CAMPI_CONTATTO,
    CAMPI_IDENTITA,
    CAMPI_IDENTITA_STAFF,
    Appartenenza,
    AppartenenzaSquadriglia,
    Persona,
    RelazioneTutela,
    RuoloAppartenenza,
    VisibilitaGenitori,
)
from apps.core.anno import compie_anni, fra_mesi
from apps.organizzazione.models import (
    INCARICHI_DI_SQUADRIGLIA,
    RUOLI_DI_SQUADRIGLIA,
    Branca,
    EquiparazioneCsq,
    Incarico,
    RuoloIncarico,
    Squadriglia,
    TipoUnita,
    Unita,
    reparti_insieme,
)


class LivelloAccesso(StrEnum):
    """How much of a person's record a user may see."""

    NESSUNO = "nessuno"
    SQUADRIGLIA = "squadriglia"  # CSQ: base data of own patrol members (DEC-13)
    TUTORE = "tutore"  # parent with parental responsibility (DEC-16)
    PROPRIO = "proprio"  # the person themself (DEC-15)
    COMPLETO = "completo"  # any capo, everything (DEC-09)


def persona_di(user) -> Persona | None:
    """The person behind an account. None also when that person joined from the app and
    the deadline to complete passed: the account sees only its registration until then
    (DEC-125)."""
    if not getattr(user, "is_authenticated", False):
        return None
    # Seeing the app as a person without an account (DEC-528): the stand-in account of
    # `impersonazione.servizi.utente_per` carries the person.
    vista = getattr(user, "persona_vista", None)
    if vista is not None:
        return vista
    persona = Persona.objects.filter(utente=user).first()
    if persona is not None and persona.pk in _sospese(user):
        return None
    return persona


def _sospese(user) -> set[int]:
    """Members whose registration from this account is suspended: only those are
    hidden, the rest of the account works (DEC-125)."""
    from apps.iscrizioni.servizi import persone_sospese

    return persone_sospese(user)


def e_amministratore(user) -> bool:
    """Technical administrator (DEC-12): the first one from the command line, then
    appointed by the capigruppo as a role (DEC-166). Does NOT grant
    access to educational data."""
    return bool(
        getattr(user, "is_authenticated", False)
        and (
            user.amministratore_tecnico
            or user.is_superuser
            or _ha_incarico(user, {RuoloIncarico.AMMINISTRATORE})
        )
    )


def e_capo(user, al_giorno: date | None = None) -> bool:
    """Any active capo of the group, trainees and AE included (DEC-09)."""
    persona = persona_di(user)
    if persona is None:
        return False
    return (
        Appartenenza.objects.attive(al_giorno)
        .filter(persona=persona, ruolo=RuoloAppartenenza.CAPO)
        .exists()
    )


def _aspetta_buonastrada(persona: Persona) -> bool:
    """A provisional codice socio, not let in by a capogruppo while BuonaStrada's code is
    on its way (DEC-400)."""
    from apps.anagrafica.servizi import e_codice_provvisorio

    return e_codice_provvisorio(persona.codice_socio) and persona.abilitato_come_censito_il is None


def e_capo_in_attesa(user) -> bool:
    """A capo who joined from the app and is not yet in BuonaStrada (provisional codice
    socio): sees the organisation and the names, never other members' sensitive data
    (DEC-123). Their roles open nothing meanwhile (`incarichi_validi`)."""
    persona = persona_di(user)
    return persona is not None and _aspetta_buonastrada(persona) and e_capo(user)


def puo_abilitare_come_censito(user, persona: Persona) -> bool:
    """A capogruppo (or the group's AE), registered themself, lets in a capo with a
    provisional code whose joining is complete outside the app (DEC-400)."""
    from apps.anagrafica.servizi import e_codice_provvisorio

    return (
        e_capogruppo(user)
        and not e_capo_in_attesa(user)
        and e_codice_provvisorio(persona.codice_socio)
        and Appartenenza.objects.attive()
        .filter(persona=persona, ruolo=RuoloAppartenenza.CAPO)
        .exists()
    )


def puo_scrivere_codice_socio(user, persona: Persona) -> bool:
    """A capogruppo (or the group's AE), registered themself, writes BuonaStrada's real
    code of a member who still has a provisional one, and corrects it until the import
    confirms it (DEC-443)."""
    from apps.anagrafica.servizi import e_codice_provvisorio

    return (
        e_capogruppo(user)
        and not e_capo_in_attesa(user)
        and (
            e_codice_provvisorio(persona.codice_socio) or persona.codice_socio_a_mano_il is not None
        )
    )


def e_capo_censito(user) -> bool:
    """A capo who may see sensitive data: in BuonaStrada."""
    return e_capo(user) and not e_capo_in_attesa(user)


# Roles held by the ragazzi (DEC-13, DEC-66, DEC-321): valid while they are members.
RUOLI_DEI_RAGAZZI = frozenset({RuoloIncarico.CONSIGLIO_ANZIANI, *RUOLI_DI_SQUADRIGLIA})


def incarichi_validi(user) -> QuerySet[Incarico]:
    """The roles that count today for a user: THE way to ask for someone's roles.

    A role left open gives nothing on its own. A capo's role counts only while they are a
    capo of the group (DEC-20) and, with a provisional codice socio, only once let in as
    registered (DEC-123, DEC-400): until then it is shown but opens nothing. A ragazzo's
    role, and the unit treasurer's (also an R/S, DEC-11), need an active membership."""
    persona = persona_di(user)
    return Incarico.objects.none() if persona is None else incarichi_validi_di(persona)


def incarichi_validi_di(persona: Persona) -> QuerySet[Incarico]:
    """As `incarichi_validi`, for a person, with an account or without."""
    attive = Appartenenza.objects.attive().filter(persona=persona)
    da_capo = attive.filter(ruolo=RuoloAppartenenza.CAPO)
    dei_ragazzi = Q(ruolo__in=RUOLI_DEI_RAGAZZI) & Exists(attive)
    tesoriere = Q(ruolo=RuoloIncarico.TESORIERE_UNITA)
    if _aspetta_buonastrada(persona):
        # Provisional: a capo waits; a ragazzo who joined from the app does not.
        validi = dei_ragazzi | (
            tesoriere & Exists(attive.filter(ruolo=RuoloAppartenenza.RAGAZZO)) & ~Exists(da_capo)
        )
    else:
        validi = dei_ragazzi | (tesoriere & Exists(attive)) | Exists(da_capo)
    return Incarico.objects.attivi().filter(validi, persona=persona)


def _ha_incarico(user, ruoli: set[RuoloIncarico], **filtri) -> bool:
    return incarichi_validi(user).filter(ruolo__in=ruoli, **filtri).exists()


def e_capogruppo(user) -> bool:
    """A capogruppo, or the group's assistente ecclesiastico, who has the same powers
    everywhere (DEC-281)."""
    return _ha_incarico(user, {RuoloIncarico.CAPOGRUPPO, RuoloIncarico.AE_GRUPPO})


# The staff of a unit: capo unità, staff and the unit's assistente ecclesiastico (DEC-281).
STAFF_DI_UNITA = frozenset({RuoloIncarico.STAFF, RuoloIncarico.CAPO_UNITA, RuoloIncarico.AE_UNITA})


def _con_collegate(unita_ids) -> set[int]:
    """The units and those linked to them (DEC-279)."""
    ids = set(unita_ids)
    collegate = Unita.objects.filter(pk__in=ids, collegata_a__isnull=False).values_list(
        "collegata_a_id", flat=True
    )
    return ids | set(collegate)


def _unita_servite(user, ruoli=STAFF_DI_UNITA) -> set[int]:
    """Units where the user holds one of `ruoli` (staff and capo unità by default), and
    the units linked to them: the staffs of two linked units count as one for every
    permission (DEC-279)."""
    proprie = incarichi_validi(user).filter(ruolo__in=ruoli, unita__isnull=False)
    return _con_collegate(proprie.values_list("unita_id", flat=True))


def e_capo_unita(user, unita=None) -> bool:
    if unita is None:
        return _ha_incarico(user, {RuoloIncarico.CAPO_UNITA})
    return unita.pk in _unita_servite(user, {RuoloIncarico.CAPO_UNITA})


def e_staff(user, unita) -> bool:
    """Capo serving the unit: its staff, capo unità included (DEC-09, DEC-10), or the
    staff of the unit linked to it (DEC-279)."""
    return unita.pk in _unita_servite(user)


def e_tesoriere(user) -> bool:
    return _ha_incarico(user, {RuoloIncarico.TESORIERE_GRUPPO, RuoloIncarico.TESORIERE_UNITA})


def squadriglie_guidate(user) -> QuerySet[Squadriglia]:
    """Patrols in which the user is currently CSQ (DEC-13), or treated as their CSQ by the
    reparto staff (DEC-419): every CSQ permission goes through here."""
    persona = persona_di(user)
    if persona is None:
        return Squadriglia.objects.none()
    ids = incarichi_validi(user).filter(ruolo=RuoloIncarico.CSQ)
    equiparate = EquiparazioneCsq.objects.attive().filter(appartenenza__persona=persona)
    return Squadriglia.objects.filter(
        Q(pk__in=ids.values("squadriglia_id"))
        | Q(pk__in=equiparate.values("appartenenza__squadriglia_id"))
    )


def puo_equiparare_csq(user, squadriglia: Squadriglia) -> bool:
    """Treat a member as the patrol's CSQ, and stop it (DEC-419): the reparto staff, as
    for appointing CSQ and VCSQ (DEC-14); a capogruppo only as part of that staff."""
    return e_staff(user, squadriglia.unita)


def vede_equiparazione_csq(user, persona: Persona) -> bool:
    """That a member is treated as CSQ (DEC-419): the capi, the person and their parents;
    the other ragazzi see only the assigned role."""
    if e_capo(user):
        return True
    propria = persona_di(user)
    if propria is not None and propria.pk == persona.pk:
        return True
    return figli_visibili(user, "scheda").filter(pk=persona.pk).exists()


def tutelati(user) -> QuerySet[Persona]:
    """Members for whom the user exercises parental responsibility (DEC-16)."""
    persona = persona_di(user)
    if persona is None:
        return Persona.objects.none()
    return (
        Persona.objects.filter(tutori__tutore=persona, tutori__responsabilita_genitoriale=True)
        .exclude(pk__in=_sospese(user))
        .distinct()
    )


def figli_visibili(user, categoria: str) -> QuerySet[Persona]:
    """The children whose `categoria` the user still sees (`genitori_vedono`): `tutelati`
    counts the adult ones too, whatever they chose (DEC-581)."""
    figli = tutelati(user)
    return figli.filter(pk__in=[p.pk for p in figli if genitori_vedono(p, categoria)])


def _membri_squadriglie(squadriglie: QuerySet[Squadriglia]) -> QuerySet[Persona]:
    oggi = date.today()
    return Persona.objects.filter(
        Q(appartenenze_squadriglia__squadriglia__in=squadriglie)
        & Q(appartenenze_squadriglia__data_inizio__lte=oggi)
        & (
            Q(appartenenze_squadriglia__data_fine__isnull=True)
            | Q(appartenenze_squadriglia__data_fine__gt=oggi)
        )
    ).distinct()


def livello_accesso(user, persona: Persona) -> LivelloAccesso:
    if not getattr(user, "is_authenticated", False):
        return LivelloAccesso.NESSUNO
    if e_capo(user):
        return LivelloAccesso.COMPLETO
    propria = persona_di(user)
    if propria is not None and propria.pk == persona.pk:
        return LivelloAccesso.PROPRIO
    if tutelati(user).filter(pk=persona.pk).exists():
        return LivelloAccesso.TUTORE
    if _membri_squadriglie(squadriglie_guidate(user)).filter(pk=persona.pk).exists():
        return LivelloAccesso.SQUADRIGLIA
    return LivelloAccesso.NESSUNO


def persone_visibili(user) -> QuerySet[Persona]:
    """Queryset of people the user may see at least partially."""
    if not getattr(user, "is_authenticated", False):
        return Persona.objects.none()
    if e_capo(user):
        return Persona.objects.all()
    ids: set[int] = set()
    propria = persona_di(user)
    if propria is not None:
        ids.add(propria.pk)
    ids.update(tutelati(user).values_list("pk", flat=True))
    ids.update(_membri_squadriglie(squadriglie_guidate(user)).values_list("pk", flat=True))
    return Persona.objects.filter(pk__in=ids)


def scheda_apribile(request, persona_id: int) -> bool:
    """Whether the caller may open the personal file of `persona_id` (DEC-314): the same
    people as `persone_visibili`, the rule of GET /persone/{id}. Lists mark each person
    with it, so the avatar becomes a link only then; computed once per request."""
    visibili = getattr(request, "_qdc_schede_apribili", False)
    if visibili is False:
        utente = request.auth
        visibili = (
            None if e_capo(utente) else set(persone_visibili(utente).values_list("pk", flat=True))
        )
        request._qdc_schede_apribili = visibili
    return visibili is None or persona_id in visibili


def genitori_vedono(persona: Persona, categoria: str) -> bool:
    """Whether the parents of `persona` still see a category: always for a minor; for an
    adult, what they chose (DEC-26); who never chose, everything for six months, then the
    fees only (DEC-581). `categoria` is a field of VisibilitaGenitori: contatti,
    sanitarie, scheda, quote."""
    if persona.e_minorenne():
        return True
    scelta = VisibilitaGenitori.objects.filter(persona=persona).first()
    if scelta is not None and (scelta.decisa_il is not None or not getattr(scelta, categoria)):
        return getattr(scelta, categoria)
    return categoria == "quote" or not _tempo_per_scegliere_finito(persona)


MESI_PER_SCEGLIERE = 6


def genitori_vedono_tutto_fino_al(persona: Persona) -> date | None:
    """The first day the parents of an adult who never chose see the fees only: six months
    after the 18th birthday (DEC-581). None when the birth date is not known: nothing says
    they are an adult, and they stay as they are [da verificare]."""
    if persona.data_nascita is None:
        return None
    return fra_mesi(compie_anni(persona.data_nascita, 18), MESI_PER_SCEGLIERE)


def _tempo_per_scegliere_finito(persona: Persona) -> bool:
    """The six months are over, or ended early with the Partenza or by becoming a capo
    (DEC-581)."""
    from apps.progressione.models import Conclusione, TipoConclusione

    oggi = date.today()
    fine = genitori_vedono_tutto_fino_al(persona)
    if fine is not None and oggi >= fine:
        return True
    if Appartenenza.objects.filter(
        persona=persona, ruolo=RuoloAppartenenza.CAPO, data_inizio__lte=oggi
    ).exists():
        return True
    return Conclusione.objects.filter(
        periodo__persona=persona, tipo=TipoConclusione.PARTENZA, data__lte=oggi
    ).exists()


def _livello_personale(user, persona: Persona) -> LivelloAccesso:
    """The access level ignoring the capo role: own data, children."""
    propria = persona_di(user)
    if propria is not None and propria.pk == persona.pk:
        return LivelloAccesso.PROPRIO
    if tutelati(user).filter(pk=persona.pk).exists():
        return LivelloAccesso.TUTORE
    return LivelloAccesso.NESSUNO


def _vede(user, persona: Persona, categoria: str) -> bool:
    livello = livello_accesso(user, persona)
    if livello == LivelloAccesso.COMPLETO:
        if not e_capo_in_attesa(user):
            return True
        livello = _livello_personale(user, persona)  # a capo in attesa: as a parent
    if livello == LivelloAccesso.TUTORE:
        return genitori_vedono(persona, categoria)
    return livello == LivelloAccesso.PROPRIO and not persona.e_minorenne()


def puo_vedere_dati_sensibili(user, persona: Persona) -> bool:
    """Contacts and address (DEC-09, DEC-16); parents of an adult as chosen (DEC-26)."""
    return _vede(user, persona, "contatti")


def puo_vedere_scheda(user, persona: Persona) -> bool:
    """Base data of the personal file and, later, activities: hidden from the parents of
    an adult who chose so (DEC-26). Name and surname stay visible."""
    livello = livello_accesso(user, persona)
    if livello == LivelloAccesso.TUTORE:
        return genitori_vedono(persona, "scheda")
    return livello not in {LivelloAccesso.NESSUNO, LivelloAccesso.SQUADRIGLIA}


def vede_consensi_e_privacy(user, persona: Persona) -> bool:
    """The date of birth, the consents and where the privacy form stands, on the person's page: who sees their
    file, except a capo waiting for BuonaStrada, who reads those of their own family only
    (DEC-123)."""
    if e_capo_in_attesa(user) and _livello_personale(user, persona) == LivelloAccesso.NESSUNO:
        return False
    return puo_vedere_scheda(user, persona)


def puo_scegliere_visibilita_genitori(user, persona: Persona) -> bool:
    """Only the adult member themself (DEC-26)."""
    propria = persona_di(user)
    return propria is not None and propria.pk == persona.pk and not persona.e_minorenne()


def e_delegato_censimenti(user) -> bool:
    """The census delegate (DEC-458): a capo with that role, not waiting for BuonaStrada."""
    return _ha_incarico(user, {RuoloIncarico.DELEGATO_CENSIMENTI}) and not e_capo_in_attesa(user)


def puo_gestire_censimento(user) -> bool:
    """The census table (DEC-458): the capigruppo and the census delegate."""
    return (e_capogruppo(user) and not e_capo_in_attesa(user)) or e_delegato_censimenti(user)


def puo_gestire_eccezione_unita(user, persona: Persona) -> bool:
    """Who records that a ragazzo is registered on BuonaStrada in another unit (DEC-549)."""
    return (
        puo_gestire_censimento(user)
        and Appartenenza.objects.attive()
        .filter(persona=persona, ruolo=RuoloAppartenenza.RAGAZZO)
        .exists()
    )


def vede_eccezione_unita(user, persona: Persona) -> bool:
    """That exception (DEC-549): every capo, the person and their own parents. Never the
    others, a CSQ included: they have no reason to know."""
    if e_capo_censito(user):
        return True
    livello = _livello_personale(user, persona)
    if livello == LivelloAccesso.TUTORE:
        return genitori_vedono(persona, "scheda")
    return livello == LivelloAccesso.PROPRIO


def unita_censimento(user) -> set[int] | None:
    """Whose rows of the census table the user reads (DEC-516): None = every member, for who
    changes it (`puo_gestire_censimento`); the units a staff serves, read only; empty = none.
    Never a capo still waiting for BuonaStrada (DEC-123)."""
    if puo_gestire_censimento(user):
        return None
    if e_capo_in_attesa(user):
        return set()
    return _unita_servite(user)


def puo_scaricare_riepilogo_censimento(user, unita: list[Unita] | None) -> bool:
    """The summary of the census in PDF (DEC-551): the whole group (None), or its capi alone
    (DEC-552), for who manages the census; a unit also for the staff that serves it, who reads those rows already.
    """
    leggibili = unita_censimento(user)
    if leggibili is None:
        return True
    return bool(unita) and {u.pk for u in unita} <= leggibili


def puo_importare(user) -> bool:
    """BuonaStrada import: a capogruppo, the technical administrator (DEC-27), the census
    delegate (DEC-458)."""
    return e_capogruppo(user) or e_amministratore(user) or e_delegato_censimenti(user)


def solo_i_capigruppo_invitano(persona: Persona) -> bool:
    """Whose account opens more than their own data: a capo of the group, or who holds a
    role that is not the ragazzi's (DEC-575), today or already decided for later. Asked of
    the person, not of an account: they do not have one yet."""
    oggi = date.today()
    aperti = Q(data_fine__isnull=True) | Q(data_fine__gt=oggi)
    return (
        Appartenenza.objects.filter(aperti, persona=persona, ruolo=RuoloAppartenenza.CAPO).exists()
        or Incarico.objects.filter(aperti, persona=persona)
        .exclude(ruolo__in=RUOLI_DEI_RAGAZZI)
        .exists()
    )


def puo_invitare(user, persona: Persona) -> bool:
    """Invitations come from a capogruppo or a capo unità of the person's unit, or of
    the unit of a child the person is guardian of (DEC-21); a capo of the group, or who has
    a group role, only from the capigruppo (DEC-575)."""
    if e_capogruppo(user):
        return True
    if solo_i_capigruppo_invitano(persona):
        return False
    attive = Appartenenza.objects.attive()
    unita = set(attive.filter(persona=persona).values_list("unita_id", flat=True))
    unita |= set(attive.filter(persona__tutori__tutore=persona).values_list("unita_id", flat=True))
    return bool(unita & _unita_servite(user, {RuoloIncarico.CAPO_UNITA}))


def _ragazzi_e_genitori_serviti(user) -> QuerySet[Persona]:
    """The ragazzi of the units the user serves, and their parents."""
    from apps.anagrafica.models import RelazioneTutela

    ragazzi = (
        Appartenenza.objects.attive()
        .filter(unita_id__in=_unita_servite(user), ruolo=RuoloAppartenenza.RAGAZZO)
        .values("persona_id")
    )
    genitori = RelazioneTutela.objects.filter(minore_id__in=ragazzi).values("tutore_id")
    return Persona.objects.filter(Q(pk__in=ragazzi) | Q(pk__in=genitori))


def puo_mandare_nuova_password(user, persona: Persona) -> bool:
    """The email with the link for a new password (DEC-535), never shown to who sends it: the
    staff to the ragazzi of their unit and their parents, the capigruppo and the technical
    administrator to everyone. Only to an active account with an email (DEC-530)."""
    from apps.accounts.senza_email import account_senza_email

    if persona.utente_id is None or not persona.utente.is_active or account_senza_email(persona):
        return False
    if e_amministratore(user):
        return True
    if e_capo_in_attesa(user):
        return False
    return e_capogruppo(user) or _ragazzi_e_genitori_serviti(user).filter(pk=persona.pk).exists()


def puo_vedere_accesso_app(user, persona: Persona) -> bool:
    """The panel with the accounts of the person and their parents: who invites (DEC-21) and
    the staff that may send the link for a new password (DEC-535). Not the technical
    administrator as such, who has the list of the accounts (DEC-12, DEC-313)."""
    if puo_invitare(user, persona):
        return True
    return (
        not e_capo_in_attesa(user)
        and _ragazzi_e_genitori_serviti(user).filter(pk=persona.pk).exists()
    )


def autoiscrizione_consentita(persona: Persona) -> bool:
    """Under 14, the personal link works only with the feature on and the ragazzo marked
    (DEC-519); from 14 always (DEC-117)."""
    from apps.impostazioni import funzioni

    return persona.autoiscrizione_il is not None and funzioni.attiva(funzioni.AUTOISCRIZIONE)


def puo_generare_link_attivazione(user, persona: Persona) -> bool:
    """A ragazzo under 18 without an account (DEC-309, DEC-117), under 14 only when marked
    for it (DEC-519): the staff of their unit, the capigruppo, their capo squadriglia. For
    an account without an email the link gives a new password (DEC-530): never from the
    capo squadriglia (DEC-576). Who has a group role, only from the capigruppo (DEC-575)."""
    from apps.accounts.senza_email import account_senza_email

    # An account without an email gets a new password from a new link (DEC-530).
    if (persona.utente_id is not None and not account_senza_email(persona)) or e_capo_in_attesa(
        user
    ):
        return False
    eta = persona.eta()
    if eta is None or eta >= 18:
        return False
    if eta < 14 and not autoiscrizione_consentita(persona):
        return False
    if e_capogruppo(user):
        return True
    if solo_i_capigruppo_invitano(persona):
        return False
    unita = set(
        Appartenenza.objects.attive().filter(persona=persona).values_list("unita_id", flat=True)
    )
    if unita & _unita_servite(user):
        return True
    if persona.utente_id is not None:
        return False
    return _membri_squadriglie(squadriglie_guidate(user)).filter(pk=persona.pk).exists()


def puo_segnare_autoiscrizione(user, persona: Persona) -> bool:
    """Marks a ragazzo under 14 as allowed in writing by the parents to create their own
    account (DEC-519): the staff of their unit and the capigruppo, never a capo squadriglia
    nor a capo still waiting for BuonaStrada; only with the feature on and while the ragazzo
    has no account."""
    from apps.impostazioni import funzioni

    if not funzioni.attiva(funzioni.AUTOISCRIZIONE) or e_capo_in_attesa(user):
        return False
    if persona.utente_id is not None:
        return False
    eta = persona.eta()
    if eta is None or eta >= 14:
        return False
    unita = set(
        Appartenenza.objects.attive()
        .filter(persona=persona, ruolo=RuoloAppartenenza.RAGAZZO)
        .values_list("unita_id", flat=True)
    )
    if not unita:
        return False
    return e_capogruppo(user) or bool(unita & _unita_servite(user))


def tema_branca(user) -> str:
    """Theme key for the PWA (django-agesci-campania-theme): capi, lc, eg, rs, generico.

    Presentation only: never use it for authorisation.
    """
    if e_capo(user):
        return "capi"
    persona = persona_di(user)
    if persona is None:
        return "generico"
    appartenenza = (
        Appartenenza.objects.attive()
        .filter(persona=persona, ruolo=RuoloAppartenenza.RAGAZZO)
        .select_related("unita")
        .first()
    )
    if appartenenza is None:
        return "generico"
    return appartenenza.unita.branca.value.lower()


# --- Health essentials (DEC-48, DEC-50, DEC-55) ---------------------------------------


def puo_vedere_sanitarie(user, persona: Persona) -> bool:
    """Capi, parents with parental responsibility, the adult member (DEC-09, DEC-16);
    parents of an adult as chosen (DEC-26). Of a capo: themself, the capigruppo and, for a
    few days, who manages a camp or an outing they take part in; not every capo (DEC-593)."""
    if not e_capo_persona(persona):
        return _vede(user, persona, "sanitarie")
    # [da verificare] Who was a capo and left counts as one; the parents of a capo still read
    # as the capo chose (DEC-26).
    livello = _livello_personale(user, persona)
    if livello == LivelloAccesso.PROPRIO:
        return not persona.e_minorenne()
    if livello == LivelloAccesso.TUTORE and genitori_vedono(persona, "sanitarie"):
        return True
    return e_capogruppo(user) or _gestisce_uscita_di(user, persona)


def sanitarie_leggibili(request, persona: Persona) -> bool:
    """`puo_vedere_sanitarie` for a request: while acting as someone else (DEC-167, DEC-528)
    a capo's medical form opens only if the real user may read it too, or a technical
    administrator would read every capo's (DEC-593)."""
    if not puo_vedere_sanitarie(request.auth, persona):
        return False
    impersonatore = getattr(request, "impersonatore", None)
    return (
        impersonatore is None
        or not e_capo_persona(persona)
        or puo_vedere_sanitarie(impersonatore, persona)
    )


# How long before an outing who manages it reads the capi's medical forms and may download
# the envelope for the hospital (DEC-593, DEC-595).
GIORNI_PRIMA_DELL_USCITA = 3


def e_uscita(evento) -> bool:
    """A camp or an outing of the group: an outing, a camp or any event with a night; never a
    meeting (DEC-593). [da verificare] Nor an event on BuonaCaccia, run by others."""
    from django.utils import timezone

    if evento.tipo == "RIUNIONE" or evento.livello == "ESTERNO":
        return False
    if evento.tipo in ("USCITA", "CAMPO"):
        return True
    return timezone.localdate(evento.fine) > timezone.localdate(evento.inizio)


def _gestisce_uscita_di(user, persona: Persona) -> bool:
    """The user manages a camp or an outing this capo takes part in, from three days before
    to the day after its end (DEC-593). Taking part: they confirmed it themself, or a capogruppo
    did (`puo_confermare_capo`); an invitation or a mark written by who wants to read the form
    does not count."""
    from datetime import timedelta

    from django.utils import timezone

    from apps.eventi.models import Evento
    from apps.eventi.servizi import capi_confermati

    if not e_capo_censito(user):
        return False
    oggi = timezone.localdate()
    eventi = Evento.objects.filter(
        conferme_capi__persona=persona,
        annullato_il__isnull=True,
        inizio__date__lte=oggi + timedelta(days=GIORNI_PRIMA_DELL_USCITA),
        fine__date__gte=oggi - timedelta(days=1),
    )
    return any(
        e_uscita(e) and puo_gestire_evento(user, e) and persona.pk in capi_confermati(e)
        for e in eventi
    )


def puo_confermare_capo(request, evento, persona: Persona) -> bool:
    """Says that a capo goes to a camp or an outing, which opens their medical form to who
    manages it (DEC-593): the capo themself, or a capogruppo for them. While acting as someone
    else, only if the real user is a capogruppo."""
    from apps.eventi.servizi import capi_coinvolti

    if not e_uscita(evento) or evento.annullato_il is not None:
        return False
    impersonatore = getattr(request, "impersonatore", None)
    if impersonatore is not None and not e_capogruppo(impersonatore):
        return False
    propria = persona_di(request.auth)
    if not e_capogruppo(request.auth) and (propria is None or propria.pk != persona.pk):
        return False
    return persona.pk in capi_coinvolti(evento)


def giorni_busta(evento) -> tuple[date, date]:
    """The first and the last day of the envelope for the hospital: from three days before to
    the last day of the event; the day after, it leaves the devices (DEC-595)."""
    from datetime import timedelta

    from django.utils import timezone

    dal = timezone.localdate(evento.inizio) - timedelta(days=GIORNI_PRIMA_DELL_USCITA)
    return dal, timezone.localdate(evento.fine)


def puo_preparare_busta(user, evento) -> bool:
    """The envelope for the hospital (DEC-595): who manages a camp or an outing, a capo
    already in BuonaStrada. On which days, `puo_scaricare_busta`."""
    return (
        e_uscita(evento)
        and evento.annullato_il is None
        and puo_stampare_schede_evento(user, evento)
    )


def puo_scaricare_busta(user, evento) -> bool:
    from django.utils import timezone

    dal, al = giorni_busta(evento)
    return dal <= timezone.localdate() <= al and puo_preparare_busta(user, evento)


def sanitarie_nel_campo(user, persona: Persona) -> bool:
    """Whose health essentials go in the offline copy of a unit (DEC-55): every ragazzo's; a
    capo's only for themself and the capigruppo (DEC-593). Who manages an outing does not
    get them here, where they would stay after it: they have the envelope (DEC-595)."""
    if not e_capo_persona(persona):
        return puo_vedere_sanitarie(user, persona)
    propria = persona_di(user)
    return e_capogruppo(user) or (propria is not None and propria.pk == persona.pk)


def puo_modificare_sanitarie(user, persona: Persona) -> bool:
    """Parents of a minor or the adult member write them in the app (DEC-50); a capo
    may transcribe them from the signed paper form (DEC-55).

    The staff of the person's unit writes for it (DEC-09); the capigruppo for every
    unit (DEC-113).
    """
    propria = persona_di(user)
    if propria is not None and propria.pk == persona.pk:
        return not persona.e_minorenne()
    if persona.e_minorenne() and tutelati(user).filter(pk=persona.pk).exists():
        return True
    if e_capogruppo(user):
        return True
    # A capo's form is written only by who may always read it (DEC-593).
    return not e_capo_persona(persona) and _staff_della_persona(user, persona)


def vede_recapiti_del_genitore(user, genitore: Persona, figlio: Persona) -> bool:
    """A parent's phones, email and address on the pages and the papers of a child: the
    parent themself, the adult child, the capi. Of the other parent a parent reads only the
    name, and never chooses their number for the patrol (DEC-580)."""
    if e_capo_censito(user):
        return True
    propria = persona_di(user)
    if propria is None:
        return False
    return propria.pk == genitore.pk or (propria.pk == figlio.pk and not figlio.e_minorenne())


def puo_modificare_telefono_fisso(user, genitore: Persona) -> bool:
    """A parent's landline or work number on the medical forms (DEC-289): the parent, and
    the capi who write the medical form of one of their children; never the other parent
    (DEC-580)."""
    propria = persona_di(user)
    if propria is not None and propria.pk == genitore.pk:
        return True
    figli = Persona.objects.filter(tutori__tutore=genitore)
    if not figli.exists():
        return False
    return e_capogruppo(user) or any(_staff_della_persona(user, figlio) for figlio in figli)


def puo_registrare_firma_sanitaria(user, persona: Persona) -> bool:
    """The paper form signed, the prescription handed over (DEC-52, DEC-54): who receives
    the paper, the staff of the person's unit and the capigruppo (DEC-193)."""
    if e_capo_in_attesa(user):
        return False
    if e_capo_persona(persona):
        return e_capogruppo(user)  # its documents too (DEC-593)
    return e_capogruppo(user) or _staff_della_persona(user, persona)


def puo_stampare_schede_evento(user, evento) -> bool:
    """The medical forms of an event's participants, with the contacts given for it
    (DEC-53): the capi who manage the event (DEC-195), never a CSQ. Never of a meeting,
    whoever asks: inviting someone must not open their medical form (DEC-430, DEC-593).
    Which forms: `schede_stampabili`."""
    if evento.tipo == "RIUNIONE":
        return False
    return e_capo_censito(user) and puo_gestire_evento(user, evento)


def schede_stampabili(user, evento, persone: list) -> list:
    """Of the participants, whose medical forms this user prints: every ragazzo's; a capo's
    for who may read it, the capigruppo always and who manages the event only around a camp
    or an outing (DEC-593, in place of DEC-531)."""
    if not puo_stampare_schede_evento(user, evento):
        return []
    return [p for p in persone if puo_vedere_sanitarie(user, p)]


def unita_cassa_sceglibili(user):
    """The units whose cash an event of people chosen may use, besides the group's (DEC-531):
    the staff's own units, linked ones too; every active unit for the capigruppo."""
    from apps.organizzazione.models import Unita

    unita = Unita.objects.filter(attiva=True, archiviata_il__isnull=True)
    if e_capogruppo(user):
        return unita
    if e_capo_in_attesa(user):
        return Unita.objects.none()
    return unita.filter(pk__in=_unita_servite(user))


def _staff_della_persona(user, persona: Persona) -> bool:
    if e_capo_in_attesa(user):
        return False  # sensitive data and corrections wait for BuonaStrada
    unita = Appartenenza.objects.attive().filter(persona=persona).values_list("unita_id", flat=True)
    return bool(set(unita) & _unita_servite(user))


def _staff_dei_figli(user, persona: Persona) -> bool:
    """The user serves the unit of one of the person's children, active today."""
    if e_capo_in_attesa(user):
        return False
    figli = RelazioneTutela.objects.filter(tutore=persona).values("minore_id")
    unita = (
        Appartenenza.objects.attive()
        .filter(persona_id__in=figli)
        .values_list("unita_id", flat=True)
    )
    return bool(set(unita) & _unita_servite(user))


def vede_professione(user, persona: Persona) -> bool:
    """The profession (DEC-296): the person and the Co.Ca. (any capo not waiting for the
    BuonaStrada code)."""
    propria = persona_di(user)
    if propria is not None and propria.pk == persona.pk:
        return True
    return e_capo(user) and not e_capo_in_attesa(user)


class ModoConsensi(StrEnum):
    """How someone writes a member's consents (DEC-582)."""

    DIRETTO = "diretto"  # it is theirs to give: the adult member, the parents of a minor
    MODULO = "modulo"  # from the signed form, giving its date


def modo_consensi(user, persona: Persona) -> ModoConsensi | None:
    """Who writes the consents (DEC-582): the parents of a minor and the adult member as
    they choose; the staff of the person's unit and the capigruppo from the signed form;
    nobody else, the technical administrator included."""
    livello = _livello_personale(user, persona)
    if livello == LivelloAccesso.TUTORE and persona.e_minorenne():
        return ModoConsensi.DIRETTO
    if livello == LivelloAccesso.PROPRIO and not persona.e_minorenne():
        return ModoConsensi.DIRETTO
    if e_capogruppo(user) or _staff_della_persona(user, persona):
        return ModoConsensi.MODULO
    return None


def campi_correggibili(user, persona: Persona) -> set[str]:
    """BuonaStrada fields the user may correct in the app (DEC-31; who corrects what:
    DEC-129).

    The technical administrator and the capigruppo: every field of every member. The
    staff of the person's unit: everything but name, date of birth and codice fiscale.
    The parents of a minor: everything but identity (name, sex, birth, codice
    fiscale). The adult member: their own contacts, address and consents. Parents of
    an adult no longer write (DEC-26). The consents ask `modo_consensi` (DEC-582).
    """
    if e_amministratore(user) or e_capogruppo(user):
        campi = set(CAMPI_BUONASTRADA)
        if not vede_professione(user, persona):
            campi.discard("professione")
        if modo_consensi(user, persona) is None:
            campi -= set(CAMPI_CONSENSO)
        return campi
    campi: set[str] = set()
    propria = persona_di(user)
    if propria is not None and propria.pk == persona.pk and not persona.e_minorenne():
        campi |= set(CAMPI_CONTATTO) | set(CAMPI_CONSENSO)
    if persona.e_minorenne() and tutelati(user).filter(pk=persona.pk).exists():
        campi |= set(CAMPI_BUONASTRADA) - set(CAMPI_IDENTITA)
    if _staff_della_persona(user, persona):
        campi |= set(CAMPI_BUONASTRADA) - set(CAMPI_IDENTITA) | set(CAMPI_IDENTITA_STAFF)
    elif _staff_dei_figli(user, persona):
        # A parent's email, often the other parent's in BuonaStrada (DEC-490): the staff of
        # the children's unit changes it, so the parent can have an account.
        campi.add("email")
    # Nobody corrects what they may not see (DEC-296).
    if not vede_professione(user, persona):
        campi.discard("professione")
    return campi


def squadriglie_di(user) -> QuerySet[Squadriglia]:
    """Patrols the user is a member of today, CSQ and VCSQ included (DEC-13)."""
    persona = persona_di(user)
    if persona is None:
        return Squadriglia.objects.none()
    oggi = date.today()
    return Squadriglia.objects.filter(
        Q(membri__persona=persona)
        & Q(membri__data_inizio__lte=oggi)
        & (Q(membri__data_fine__isnull=True) | Q(membri__data_fine__gt=oggi))
    ).distinct()


def reparti_storia_squadriglie(user) -> list[Unita]:
    """The reparti whose patrols' history an esploratore or guida reads: their own and the
    one linked to it (DEC-407). Not the parents, not the capi (they have the unit's page)."""
    persona = persona_di(user)
    if persona is None:
        return []
    reparti: list[Unita] = []
    for appartenenza in (
        Appartenenza.objects.attive()
        .filter(persona=persona, ruolo=RuoloAppartenenza.RAGAZZO, unita__tipo=TipoUnita.REPARTO)
        .select_related("unita__collegata_a")
    ):
        reparti += [r for r in reparti_insieme(appartenenza.unita) if r not in reparti]
    return reparti


def _serve_un_reparto(user) -> bool:
    """On the staff of a reparto, or of the unit linked to it (DEC-279)."""
    return (
        not e_capo_in_attesa(user)
        and Unita.objects.filter(pk__in=_unita_servite(user), tipo=TipoUnita.REPARTO).exists()
    )


def puo_vedere_animali(user) -> bool:
    """The list of the patrol animals: ragazzi and staff of the reparti, capigruppo (DEC-350).
    The image next to a patrol's name shows to whoever sees that name (DEC-353)."""
    if e_capogruppo(user) or _serve_un_reparto(user):
        return True
    persona = persona_di(user)
    return (
        persona is not None
        and Appartenenza.objects.attive()
        .filter(persona=persona, ruolo=RuoloAppartenenza.RAGAZZO, unita__tipo=TipoUnita.REPARTO)
        .exists()
    )


def puo_modificare_animali(user) -> bool:
    """The staff of a reparto and the capigruppo, as for the patrols (DEC-112, DEC-350)."""
    return e_capogruppo(user) or _serve_un_reparto(user)


def puo_vedere_incarichi_squadriglia(user, squadriglia: Squadriglia) -> bool:
    """The roles of a patrol: its members, their parents and the capi (DEC-321)."""
    if e_capo(user) and not e_capo_in_attesa(user):
        return True
    if squadriglie_di(user).filter(pk=squadriglia.pk).exists():
        return True
    membri = AppartenenzaSquadriglia.objects.attive().filter(squadriglia=squadriglia)
    return figli_visibili(user, "scheda").filter(pk__in=membri.values("persona_id")).exists()


# --- Minutes (DEC-322…DEC-331) ---------------------------------------------------------------


def puo_indicare_redattore(user, evento) -> bool:
    """Who decides who writes the minutes, and may always write them: the CSQ and the staff
    for a patrol, the staff for the reparto councils, the capigruppo for the Co.Ca. (DEC-324)."""
    from apps.verbali.models import TipoVerbale
    from apps.verbali.servizi import tipo_di

    tipo = tipo_di(evento)
    if tipo is None or e_capo_in_attesa(user):
        return False
    if tipo == TipoVerbale.SCELTI:
        return puo_gestire_evento(user, evento)
    if tipo in (TipoVerbale.COCA, TipoVerbale.ASSEMBLEA):
        return e_capogruppo(user)
    if tipo == TipoVerbale.GENITORI:
        # The capigruppo, and the staff when the meeting is of one unit only.
        unita = _unita_ids_evento(evento) if evento.livello == "UNITA" else []
        return e_capogruppo(user) or (len(unita) == 1 and unita[0] in _unita_servite(user))
    if tipo == TipoVerbale.SQUADRIGLIA:
        squadriglia = evento.squadriglia
        return (
            e_staff(user, squadriglia.unita)
            or squadriglie_guidate(user).filter(pk=squadriglia.pk).exists()
        )
    return bool(set(_unita_ids_evento(evento)) & _unita_servite(user))


def _socio_attivo(persona: Persona | None) -> bool:
    return persona is not None and Appartenenza.objects.attive().filter(persona=persona).exists()


def _figli_attivi(user, categoria: str | None = None) -> QuerySet[Persona]:
    """The children who are members today (DEC-590); with a `categoria`, those of whom the
    parent still sees it (DEC-581)."""
    figli = figli_visibili(user, categoria) if categoria else tutelati(user)
    return figli.filter(pk__in=Appartenenza.objects.attive().values("persona_id"))


def _titolo_per_riunione(user, evento) -> bool:
    """Having been invited, or chosen to write, still counts (DEC-589, DEC-590): at the Co.Ca.
    and at a staff meeting while a capo in BuonaStrada; at a meeting of the parents or at the
    assembly while a member or the parent of one; elsewhere while an active member."""
    from apps.verbali.models import TipoVerbale
    from apps.verbali.servizi import tipo_di

    tipo = tipo_di(evento)
    if tipo in (TipoVerbale.COCA, TipoVerbale.STAFF):
        return e_capo_censito(user)
    if _socio_attivo(persona_di(user)):
        return True
    return tipo in (TipoVerbale.GENITORI, TipoVerbale.ASSEMBLEA) and _figli_attivi(user).exists()


def e_redattore(user, verbale) -> bool:
    """Chosen to write the minutes, while they still have to do with that meeting (DEC-589);
    afterwards who chooses the writer goes on with them."""
    persona = persona_di(user)
    return (
        persona is not None
        and verbale.redattore_id == persona.pk
        and _titolo_per_riunione(user, verbale.evento)
    )


def puo_scrivere_verbale(user, verbale) -> bool:
    if verbale.definitivo:
        return False
    return puo_indicare_redattore(user, verbale.evento) or e_redattore(user, verbale)


def puo_leggere_verbale(user, verbale) -> bool:
    """In draft: who writes it, who chooses and the capi. Definitive: the capi; for the
    councils also who was invited; for a patrol its members and their parents; the Co.Ca.
    is for the capi only (DEC-323, DEC-324). Never who left the group (DEC-590)."""
    from apps.verbali.models import TipoVerbale
    from apps.verbali.servizi import tipo_di

    evento = verbale.evento
    tipo = tipo_di(evento)
    if tipo is None:
        return False
    if tipo == TipoVerbale.STAFF:
        # Who is invited and the capigruppo, not every capo (DEC-401).
        if e_capo_in_attesa(user):
            return False
        if e_capogruppo(user) or puo_indicare_redattore(user, evento):
            return True
        if e_redattore(user, verbale):
            return True
        persona = persona_di(user)
        return (
            verbale.definitivo
            and e_capo_censito(user)
            and evento.partecipazioni.filter(persona=persona).exists()
        )
    if tipo == TipoVerbale.SCELTI:
        # Who sees the meeting, not every capo (DEC-430).
        if e_capo_in_attesa(user):
            return False
        if puo_indicare_redattore(user, evento) or e_redattore(user, verbale):
            return True
        return verbale.definitivo and eventi_visibili(user).filter(pk=evento.pk).exists()
    if e_capo(user) and not e_capo_in_attesa(user):
        return True
    if puo_indicare_redattore(user, evento) or e_redattore(user, verbale):
        return True
    if not verbale.definitivo or tipo == TipoVerbale.COCA:
        return False
    invitati = evento.partecipazioni.values("persona_id")
    persona = persona_di(user)
    if (
        persona is not None
        and invitati.filter(persona=persona).exists()
        and _titolo_per_riunione(user, evento)
    ):
        return True
    if tipo != TipoVerbale.SQUADRIGLIA:
        return False
    if squadriglie_di(user).filter(pk=evento.squadriglia_id).exists():
        return True
    membri = AppartenenzaSquadriglia.objects.attive().filter(squadriglia=evento.squadriglia_id)
    figli = _figli_attivi(user, "scheda").filter(
        Q(pk__in=invitati.values("persona_id")) | Q(pk__in=membri.values("persona_id"))
    )
    return figli.exists()


def puo_leggere_ordine_del_giorno(user, evento) -> bool:
    """Who sees the meeting; at the Co.Ca. only the capi (DEC-362, DEC-365)."""
    from apps.verbali.models import TipoVerbale
    from apps.verbali.servizi import CON_ORDINE_DEL_GIORNO, tipo_di

    tipo = tipo_di(evento)
    if tipo not in CON_ORDINE_DEL_GIORNO or e_capo_in_attesa(user):
        return False
    if tipo == TipoVerbale.COCA:
        return e_capo(user)
    return eventi_visibili(user).filter(pk=evento.pk).exists()


def puo_scrivere_ordine_del_giorno(user, evento) -> bool:
    """Who manages the meeting (DEC-362)."""
    return puo_leggere_ordine_del_giorno(user, evento) and puo_gestire_evento(user, evento)


def puo_gestire_verbale_collegato(user, evento) -> bool:
    """Separate minutes from a template: who decides on the minutes, never someone chosen to
    write (DEC-339)."""
    return puo_indicare_redattore(user, evento)


def puo_leggere_verbale_collegato(user, collegato) -> bool:
    """In draft only who manages it: the one of the Co.Ca. carries personal data of the Capi
    Gruppo. Definitive, like the minutes of that meeting (DEC-323, DEC-339)."""
    if not collegato.definitivo:
        return puo_gestire_verbale_collegato(user, collegato.evento)
    return puo_leggere_verbale(user, collegato)


def riunioni_dei_verbali(user, riunioni):
    """Narrow `riunioni` to those whose minutes the user might read, before asking
    `puo_leggere_verbale` one by one (DEC-460). Every capo may read some minutes of any
    meeting; anyone else only where they, or a child, were invited or are in the patrol, or
    where they write or choose who writes."""
    if e_capo(user) and not e_capo_in_attesa(user):
        return riunioni
    persona = persona_di(user)
    persone = list(figli_visibili(user, "scheda").values_list("pk", flat=True))
    if persona is not None:
        persone.append(persona.pk)
    squadriglie = set(
        AppartenenzaSquadriglia.objects.attive()
        .filter(persona__in=persone)
        .values_list("squadriglia_id", flat=True)
    ) | set(squadriglie_guidate(user).values_list("pk", flat=True))
    vicine = Q(partecipazioni__persona__in=persone) | Q(squadriglia__in=squadriglie)
    if persona is not None:
        vicine |= Q(verbale__redattore=persona)
    return riunioni.filter(vicine).distinct()


def vede_verbali(user) -> bool:
    """The «Verbali» page in the menu: who reads at least one set of minutes (DEC-460)."""
    from apps.eventi.models import Evento
    from apps.verbali.models import Verbale, VerbaleCollegato

    if e_capo(user) and not e_capo_in_attesa(user):
        return True
    riunioni = riunioni_dei_verbali(user, Evento.objects.all())
    verbali = Verbale.objects.filter(evento__in=riunioni, non_previsto=False).select_related(
        "evento"
    )
    if any(puo_leggere_verbale(user, v) for v in verbali):
        return True
    collegati = VerbaleCollegato.objects.filter(evento__in=riunioni).select_related("evento")
    return any(puo_leggere_verbale_collegato(user, c) for c in collegati)


def puo_gestire_convocazione(user, evento) -> bool:
    """Send the convocation and add its attachments: who decides on the minutes (DEC-327)."""
    return puo_indicare_redattore(user, evento)


def puo_leggere_convocazione(user, evento) -> bool:
    """Attachments of the convocation: who is invited, while in the group (DEC-590), and the
    capi, before any minutes."""
    if e_capo(user) and not e_capo_in_attesa(user):
        return True
    persona = persona_di(user)
    if (
        persona is not None
        and evento.partecipazioni.filter(persona=persona).exists()
        and _titolo_per_riunione(user, evento)
    ):
        return True
    return puo_gestire_convocazione(user, evento)


def puo_vedere_accessi_verbale(user) -> bool:
    """Who read the minutes of the Co.Ca., of a staff or of people chosen (DEC-329,
    DEC-592)."""
    return e_capogruppo(user)


def puo_impostare_telefono_squadriglia(user, persona: Persona) -> bool:
    """Which phone the patrol sees and whether to hide it (DEC-13, DEC-115):
    the parents of a minor, the adult member, the staff of the unit and the
    capigruppo."""
    propria = persona_di(user)
    if propria is not None and propria.pk == persona.pk:
        return not persona.e_minorenne()
    if persona.e_minorenne() and tutelati(user).filter(pk=persona.pk).exists():
        return True
    return e_capogruppo(user) or _staff_della_persona(user, persona)


def puo_usare_rubrica(user) -> bool:
    """Phone numbers into the phone's contacts, as a vCard file (DEC-302): the capi and
    the capo squadriglia. Only numbers they already see: `rubrica_squadriglia` for the
    CSQ, `puo_vedere_dati_sensibili` for a capo."""
    return e_capo(user) or squadriglie_guidate(user).exists()


def rubrica_squadriglia(user) -> tuple[QuerySet[Persona], QuerySet[Persona]]:
    """The members of the patrols the user leads and their parents with
    parental responsibility: what the CSQ sees in their patrol (DEC-13, DEC-115)."""
    membri = _membri_squadriglie(squadriglie_guidate(user))
    genitori = Persona.objects.filter(
        tutele__minore__in=membri, tutele__responsabilita_genitoriale=True
    ).distinct()
    return membri, genitori


def puo_gestire_diritti(user) -> bool:
    """Requests from data subjects, the full export and erasure: the capigruppo
    (DEC-98, DEC-102, DEC-136)."""
    return e_capogruppo(user)


def puo_registrare_uscita(user, persona: Persona) -> bool:
    """Record that someone left the group (DEC-420): the staff of the unit for its ragazzi,
    the capigruppo for everyone, capi included."""
    if e_capogruppo(user):
        return True
    attive = Appartenenza.objects.attive().filter(persona=persona)
    if attive.filter(ruolo=RuoloAppartenenza.CAPO).exists():
        return False
    return _staff_della_persona(user, persona)


def puo_annullare_uscita(user, uscita) -> bool:
    """Undo it: who could record it, for the units the person was in that day (DEC-420)."""
    if e_capogruppo(user):
        return True
    if e_capo_in_attesa(user):
        return False
    c = uscita.chiusure or {}
    ids = {x["pk"] for x in c.get("chiusi", []) if x["modello"] == "appartenenza"}
    periodi = list(Appartenenza.objects.filter(pk__in=ids))
    periodi += [
        Appartenenza(**{k: v for k, v in x["campi"].items() if k in ("unita_id", "ruolo")})
        for x in c.get("eliminati", [])
        if x["modello"] == "appartenenza"
    ]
    if any(p.ruolo == RuoloAppartenenza.CAPO for p in periodi):
        return False
    return bool({p.unita_id for p in periodi} & _unita_servite(user))


def puo_gestire_correzioni(user) -> bool:
    """The capigruppo, and the technical administrator, forward corrections to the
    regional office or discard them (DEC-31, DEC-129)."""
    return e_capogruppo(user) or e_amministratore(user)


def puo_scaricare_campo(user) -> bool:
    """Offline download of a unit's essentials: capi only (DEC-95), once in BuonaStrada."""
    return e_capo_censito(user)


def puo_vedere_registro_accessi(user) -> bool:
    """The log of reads of sensitive data is for the Co.Ca. (DEC-101)."""
    return e_capo_censito(user)


# --- Devices (DEC-23, DEC-97) -------------------------------------------------------------


def puo_gestire_account(user) -> bool:
    """The list of every account and what may be done to them (DEC-313)."""
    return e_amministratore(user)


def puo_gestire_gruppi_google(user) -> bool:
    """The mailing lists (DEC-558): prefixes, which groups, everyone's address, also written
    in their place. Capigruppo and the technical administrator."""
    return e_capogruppo(user) or e_amministratore(user)


def puo_vedere_gruppi_google(user, unita: Unita) -> bool:
    """The addresses of a unit's lists, to write to them, and who has no email: its staff and
    who manages them (DEC-558)."""
    return puo_gestire_gruppi_google(user) or e_staff(user, unita)


def puo_revocare_dispositivi_altrui(user) -> bool:
    """Capigruppo (DEC-23, DEC-97) and the technical administrator, who manages
    accounts (DEC-12)."""
    return e_capogruppo(user) or e_amministratore(user)


def calendario_attivo(user) -> bool:
    """The secret address of the calendar works only for an account with an active member,
    themself or a child (DEC-578)."""
    persona = persona_di(user)
    if persona is None:
        return False
    return (
        Appartenenza.objects.attive()
        .filter(Q(persona=persona) | Q(persona__in=tutelati(user)))
        .exists()
    )


# --- Units, staff and roles (DEC-10, DEC-11, DEC-14, DEC-18) ------------------------------
# Who appoints CSQ/VCSQ, group roles and unit treasurers: DEC-111.


def puo_vedere_organizzazione(user) -> bool:
    """Units, staff and roles: any capo (DEC-09)."""
    return e_capo(user)


def vede_avvisi_sulle_persone(user) -> bool:
    """The warnings of the unit's page that say something of a person (their sex, their
    birthday, no account): not a capo in attesa (DEC-123)."""
    return e_capo_censito(user)


def puo_cercare_assistenti(user) -> bool:
    """Which capi are priests, from their profession: only who may appoint an assistente
    ecclesiastico, of the group or of a unit (DEC-281, DEC-296)."""
    return e_capogruppo(user) or e_capo_unita(user)


def puo_esportare_incarichi(user) -> bool:
    """The PDF list of the group's roles: the capigruppo only (DEC-284)."""
    return e_capogruppo(user)


def puo_vedere_incarichi_di_gruppo(user) -> bool:
    """Capigruppo and group treasurers, and the list of capi to choose them from: any
    capo, and the technical administrator, who appoints the first capogruppo."""
    return e_capo(user) or e_amministratore(user)


def puo_definire_incarichi(user) -> bool:
    """New roles for the capi: the capigruppo only (DEC-347). Reading the list follows
    `puo_vedere_incarichi_di_gruppo`."""
    return e_capogruppo(user)


def puo_gestire_unita(user) -> bool:
    """Create, rename, link and close units: capigruppo (DEC-10)."""
    return e_capogruppo(user)


def puo_gestire_squadriglie(user, unita: Unita) -> bool:
    """Create, close and compose the patrols: the staff of the reparto and the
    capigruppo (DEC-112)."""
    return e_capogruppo(user) or e_staff(user, unita)


def puo_nominare_fiamma(user, unita: Unita) -> bool:
    """Who carries the reparto's flame: its staff, linked reparto included, and the
    capigruppo (DEC-525); never a capo waiting for BuonaStrada."""
    if e_capo_in_attesa(user):
        return False
    return e_capogruppo(user) or e_staff(user, unita)


def puo_scegliere_animale(user, squadriglia: Squadriglia) -> bool:
    """The animal of a patrol created without one (DEC-409): its CSQ, once, and the reparto
    staff and the capigruppo, while it still has its provisional name."""
    if not (squadriglia.attiva and squadriglia.provvisoria):
        return False
    return (
        puo_gestire_squadriglie(user, squadriglia.unita)
        or squadriglie_guidate(user).filter(pk=squadriglia.pk).exists()
    )


def bozze_dei_capi_squadriglia(user):
    """The open drafts of the patrols (DEC-410) the staff shows to their future CSQ and VCSQ,
    and to who is marked there as treated as CSQ (DEC-419), where the user is one of them:
    read only."""
    from apps.organizzazione.models import BozzaSquadriglie, StatoBozza

    persona = persona_di(user)
    if persona is None:
        return BozzaSquadriglie.objects.none()
    return (
        BozzaSquadriglie.objects.filter(stato=StatoBozza.APERTA, visibile_ai_capi_squadriglia=True)
        .filter(
            Q(squadriglie__capo=persona)
            | Q(squadriglie__vice=persona)
            | Q(membri__persona=persona, membri__equiparato=True)
        )
        .distinct()
    )


def puo_leggere_bozza_squadriglie(user, bozza) -> bool:
    """Who prepares it (the reparto staff and the capigruppo) and, when the staff shows it,
    its future CSQ and VCSQ (DEC-410)."""
    return (
        puo_gestire_squadriglie(user, bozza.unita)
        or bozze_dei_capi_squadriglia(user).filter(pk=bozza.pk).exists()
    )


def puo_scaricare_bozza_squadriglie(user, bozza) -> bool:
    """The PDF of an open draft (DEC-411): the capi of the Co.Ca. in BuonaStrada, or let in as
    such by a capogruppo (DEC-400), and the capigruppo; never the CSQ."""
    from apps.organizzazione.models import StatoBozza

    return bozza.stato == StatoBozza.APERTA and (e_capogruppo(user) or e_capo_censito(user))


def staff_dell_unita(unita: Unita) -> list[Persona]:
    """The unit staff, also of the unit linked to it (DEC-279): told when a CSQ names the
    patrol (DEC-409), or by a notice for everyone (DEC-547)."""
    return list(
        Persona.objects.filter(
            pk__in=Incarico.objects.attivi()
            .filter(ruolo__in=STAFF_DI_UNITA, unita_id__in=_con_collegate({unita.pk}))
            .values("persona_id")
        ).select_related("utente")
    )


def puo_vedere_deroghe_squadriglia(user) -> bool:
    """Exceptions to single-sex patrols (special-category data): the Co.Ca. only, never
    ragazzi, CSQ or parents. DEC-132."""
    return e_capo_censito(user)


def puo_gestire_deroghe_squadriglia(user) -> bool:
    """The Co.Ca. decides; a capogruppo records and revokes the exception."""
    return e_capogruppo(user)


def puo_nominare(
    user, ruolo: RuoloIncarico, unita: Unita | None = None, squadriglia: Squadriglia | None = None
) -> bool:
    """Who may open or close a role (the same rule for both)."""
    if ruolo in {RuoloIncarico.CAPOGRUPPO, RuoloIncarico.TESORIERE_GRUPPO}:
        # Capigruppo in office; the technical administrator only when there is none
        # (first start, or both seats vacant).
        if e_capogruppo(user):
            return True
        return (
            e_amministratore(user)
            and not Incarico.objects.attivi().filter(ruolo=RuoloIncarico.CAPOGRUPPO).exists()
        )
    if ruolo in {RuoloIncarico.STAFF, RuoloIncarico.CAPO_UNITA}:
        return e_capogruppo(user)  # DEC-10
    if ruolo in {
        RuoloIncarico.SUPPORTO_GRUPPO,
        RuoloIncarico.SUPPORTO_EDUCATIVO,
        RuoloIncarico.A_DISPOSIZIONE,
        RuoloIncarico.AMMINISTRATORE,
        RuoloIncarico.AE_GRUPPO,
        RuoloIncarico.DELEGATO_CENSIMENTI,
    }:
        return e_capogruppo(user)  # DEC-165, DEC-166, DEC-281, DEC-293, DEC-458
    if ruolo in {RuoloIncarico.TESORIERE_UNITA, RuoloIncarico.AE_UNITA}:
        return e_capogruppo(user) or (unita is not None and e_capo_unita(user, unita))
    if ruolo == RuoloIncarico.DEFINITO:
        return e_capogruppo(user)  # DEC-347
    if ruolo in {RuoloIncarico.CSQ, RuoloIncarico.VCSQ}:
        return squadriglia is not None and e_staff(user, squadriglia.unita)  # DEC-14
    if ruolo in INCARICHI_DI_SQUADRIGLIA:
        # The CSQ and the reparto staff; a capogruppo only as part of that staff (DEC-321).
        return squadriglia is not None and (
            e_staff(user, squadriglia.unita)
            or squadriglie_guidate(user).filter(pk=squadriglia.pk).exists()
        )
    if ruolo == RuoloIncarico.CONSIGLIO_ANZIANI:
        return (
            unita is not None
            and unita.branca == Branca.LC
            and not e_capo_in_attesa(user)
            and e_staff(user, unita)
        )  # DEC-182
    return False


# --- Joining from the app (DEC-120…DEC-127) --------------------------------------------


def puo_portare_in_coca(user, persona: Persona) -> bool:
    """A parent who becomes a capo: a capogruppo brings them into the Co.Ca. from the
    parent's card (DEC-307). Only for a parent not already in the Co.Ca."""
    if not e_capogruppo(user) or e_capo_in_attesa(user):
        return False
    from apps.anagrafica.models import RelazioneTutela

    if not RelazioneTutela.objects.filter(tutore=persona).exists():
        return False
    return not (
        Appartenenza.objects.attive().filter(persona=persona, ruolo=RuoloAppartenenza.CAPO).exists()
    )


def puo_annullare_passaggio_in_coca(user, persona: Persona) -> bool:
    """Undone by a capogruppo while the codice socio is still provisional (DEC-307)."""
    if not e_capogruppo(user) or e_capo_in_attesa(user):
        return False
    from apps.iscrizioni.servizi import passaggio_annullabile

    return passaggio_annullabile(persona) is not None


def puo_creare_codici(user, unita: Unita) -> bool:
    """Registration codes: the unit staff for their unit, the capigruppo for any; for
    the Co.Ca. only the capigruppo."""
    if e_capogruppo(user):
        return True
    if unita.tipo == TipoUnita.COMUNITA_CAPI or e_capo_in_attesa(user):
        return False
    return e_staff(user, unita)


def puo_approvare_iscrizione(user, unita: Unita) -> bool:
    """Ragazzi: the unit staff or the capigruppo; capi (Co.Ca.): the capigruppo."""
    return puo_creare_codici(user, unita)


def unita_da_approvare(user) -> QuerySet[Unita]:
    """Units whose registration requests the user decides."""
    if e_capogruppo(user):
        return Unita.objects.all()
    if e_capo_in_attesa(user):
        return Unita.objects.none()
    return Unita.objects.filter(pk__in=_unita_servite(user)).exclude(tipo=TipoUnita.COMUNITA_CAPI)


def puo_completare_iscrizione(user, richiesta) -> bool:
    """Data and signed forms of a registration (DEC-124): who decides on it, and the account
    that asked only while it is to complete (DEC-573). Afterwards the ordinary rules on the
    member apply: who loses the parental responsibility reads nothing more here."""
    from apps.iscrizioni.models import DA_COMPLETARE

    if puo_approvare_iscrizione(user, richiesta.unita):
        return True
    return richiesta.utente_id == user.pk and (
        richiesta.persona_id is None or richiesta.stato in DA_COMPLETARE
    )


def puo_gestire_modulistica(user) -> bool:
    """Blank forms for the families: the capigruppo."""
    return e_capogruppo(user)


def puo_gestire_iscrizioni_buonastrada(user) -> bool:
    """The list of registrations to enter in BuonaStrada, its exports, "inserita": the
    capigruppo (DEC-127) and the census delegate, who enters the members on BuonaStrada (DEC-458).
    """
    return e_capogruppo(user) or e_delegato_censimenti(user)


# --- Fees and payments (DEC-11, DEC-16, DEC-80…DEC-84, DEC-92) ----------------------------
# Only the group sets the fees (DEC-145); payments are recorded by the treasurers, the
# capigruppo, and the capo unità and staff of the member's unit (DEC-148); agevolazioni
# by the capigruppo and the group treasurer (DEC-147). A capo not yet in BuonaStrada
# sees no fees of others (DEC-149).


def _unita_della_persona(persona: Persona) -> QuerySet:
    return Appartenenza.objects.attive().filter(persona=persona).values("unita_id")


def puo_gestire_quote(user) -> bool:
    """Fee types, issue, cancellation, spouses for the discount: the group only."""
    return e_capogruppo(user) or _ha_incarico(user, {RuoloIncarico.TESORIERE_GRUPPO})


def puo_collegare_paypal(user) -> bool:
    """Link and unlink the group's PayPal Business account (DEC-533): the capigruppo, the
    group treasurer, the technical administrator."""
    return not e_capo_in_attesa(user) and (puo_gestire_quote(user) or e_amministratore(user))


def _con_cassa_comune(unita_ids) -> set[int]:
    """The units and, when their cash is shared, the linked ones (DEC-288): the
    treasurers of either unit count for both."""
    unita_ids = set(unita_ids)
    if not unita_ids:
        return unita_ids
    collegate = Unita.objects.filter(
        pk__in=unita_ids, cassa_comune_dal__isnull=False, collegata_a__isnull=False
    ).values_list("collegata_a_id", flat=True)
    return unita_ids | set(collegate)


def _unita_del_tesoriere(user) -> set[int]:
    """Units of a unit treasurer, both of a pair with shared cash (DEC-288)."""
    return _con_cassa_comune(
        incarichi_validi(user)
        .filter(ruolo=RuoloIncarico.TESORIERE_UNITA)
        .values_list("unita_id", flat=True)
    )


def puo_vedere_situazione_quote(user, unita: Unita | None = None) -> bool:
    """Who paid and who did not: the Co.Ca. (DEC-92) and, for their unit, its treasurer
    even if an R/S (DEC-11)."""
    if e_capo_censito(user):
        return True
    if unita is None:
        return False
    return unita.pk in _unita_del_tesoriere(user)


def unita_situazione_quote(user) -> list[int]:
    """Units whose payment situation the user may see (menus of the PWA)."""
    if e_capo_censito(user):
        return list(Unita.objects.filter(attiva=True).values_list("pk", flat=True))
    return sorted(_unita_del_tesoriere(user))


def puo_vedere_quote(user, persona: Persona) -> bool:
    """The fees of one member: the Co.Ca., the treasurer of their unit, the member,
    their parents (of an adult while still linked, DEC-26)."""
    if e_capo_censito(user):
        return True
    livello = _livello_personale(user, persona)
    if livello == LivelloAccesso.PROPRIO:
        return True
    if livello == LivelloAccesso.TUTORE:
        return genitori_vedono(persona, "quote")
    unita = set(_unita_della_persona(persona).values_list("unita_id", flat=True))
    return bool(unita & _unita_del_tesoriere(user))


def puo_registrare_pagamenti(user, persona: Persona) -> bool:
    """Treasurers and capigruppo; capo unità and staff of the member's unit (they take
    the cash at meetings). A treasurer may be an R/S (DEC-11)."""
    if e_capo_in_attesa(user):
        return False
    if puo_gestire_quote(user):
        return True
    unita = set(_unita_della_persona(persona).values_list("unita_id", flat=True))
    return bool(unita & _unita_servite(user)) or bool(unita & _unita_del_tesoriere(user))


def puo_verificare_segnalazione(user, segnalazione) -> bool:
    """A payment the family reported (DEC-255): who may record payments for every member
    whose fees it covers."""
    return all(puo_registrare_pagamenti(user, q.persona) for q in segnalazione.quote.all())


def puo_gestire_quote_esterne(user) -> bool:
    """The fees of people not in the registry, after an event (DEC-461): who keeps the
    group's fees, the capigruppo and the group treasurer. They alone see the names."""
    return not e_capo_in_attesa(user) and puo_gestire_quote(user)


def puo_vedere_pagamento(user, pagamento) -> bool:
    """A receipt: who sees the fees of every member it pays; for someone not in the registry
    who manages those fees (DEC-461), as there is no member to ask about."""
    if pagamento.evento_id:
        return puo_gestire_quote_esterne(user)
    persone = Persona.objects.filter(quote__pagamenti__pagamento=pagamento).distinct()
    return all(puo_vedere_quote(user, p) for p in persone)


def puo_annullare_pagamento(user, pagamento) -> bool:
    """The capigruppo and the group treasurer; who recorded it, until a cash check of
    a box it went into (DEC-148) and only while still allowed to record payments for every
    person of the receipt (DEC-587). Never one PayPal collected inside the app (DEC-533): the
    money is really there, it is given back; and it is recorded by the family itself."""
    if hasattr(pagamento, "ordine_paypal"):
        return False
    if puo_gestire_quote(user):
        return True
    if pagamento.registrato_da_id is None or pagamento.registrato_da_id != user.pk:
        return False
    persone = list(Persona.objects.filter(quote__pagamenti__pagamento=pagamento).distinct())
    if not persone or not all(puo_registrare_pagamenti(user, p) for p in persone):
        return False  # nobody of the registry on it (DEC-461): the group only
    from apps.cassa.models import VerificaCassa

    casse = pagamento.movimenti.values("cassa_id")
    return not VerificaCassa.objects.filter(
        cassa_id__in=casse, creato_il__gt=pagamento.creato_il
    ).exists()


def puo_restituire_quota(user, pagamento) -> bool:
    """Give money of a paid fee back to the family (DEC-472): money leaves the group's cash,
    so the capigruppo and the group treasurer, as for cancelling any payment."""
    return not e_capo_in_attesa(user) and puo_gestire_quote(user)


def puo_lasciare_credito(user, evento) -> bool:
    """Who no longer takes part in an event (DEC-553): leave what they paid, or a part of it, as
    a credit for the next fees. The capigruppo and the group treasurer; for a unit's event its
    staff too, who never give money back (`puo_restituire_quota`)."""
    if e_capo_in_attesa(user):
        return False
    if puo_gestire_quote(user):
        return True
    if evento.di_scelti:
        unita = {evento.unita_cassa_id} - {None}
    elif evento.livello in ("UNITA", "SQUADRIGLIA"):
        unita = set(_unita_ids_evento(evento))
    else:
        return False
    return bool(unita & _unita_servite(user))


def puo_rimborsare_credito(user) -> bool:
    """Money really goes out: as for a fee given back (DEC-472, DEC-553)."""
    return not e_capo_in_attesa(user) and puo_gestire_quote(user)


def puo_vedere_agevolazioni(user) -> bool:
    """The Co.Ca. decides and sees them; never an R/S treasurer (DEC-82, DEC-11). The
    family sees the amount on its own fees (serialised separately)."""
    return e_capo_censito(user)


def puo_vedere_agevolazione_di(user, persona: Persona) -> bool:
    """The agevolazione on one member's fee: the Co.Ca., and the family on its own
    fees (DEC-82), the parents of an adult while they still see them (DEC-26)."""
    if puo_vedere_agevolazioni(user):
        return True
    livello = _livello_personale(user, persona)
    if livello == LivelloAccesso.TUTORE:
        return genitori_vedono(persona, "quote")
    return livello != LivelloAccesso.NESSUNO


def vede_importi_quota(user, persona: Persona) -> bool:
    """Amount, discount and what is due of one member's fees. A unit treasurer who is an R/S
    sees only what was paid and what is left: the difference would tell the agevolazione
    (DEC-586). The same people as the agevolazione itself."""
    return puo_vedere_agevolazione_di(user, persona)


def puo_registrare_agevolazioni(user) -> bool:
    return e_capo_censito(user) and puo_gestire_quote(user)


# --- Cash book (DEC-11, DEC-85…DEC-88) ------------------------------------------------------
# The group sets up the cash boxes (DEC-150); the group treasurer and the capigruppo record on all of them, the unit
# treasurer and the capo unità for their unit; the Co.Ca. sees everything, an R/S
# treasurer only their unit (DEC-151).


def _unita_tesoreria(user) -> set[int]:
    """Units whose cash the user keeps: unit treasurer or capo unità; both units of a
    pair with shared cash (DEC-288)."""
    return _con_cassa_comune(
        incarichi_validi(user)
        .filter(ruolo__in={RuoloIncarico.TESORIERE_UNITA, RuoloIncarico.CAPO_UNITA})
        .values_list("unita_id", flat=True)
    )


def puo_gestire_casse(user) -> bool:
    """Create cash boxes and set their initial balance: the group."""
    return puo_gestire_quote(user)


def puo_spostare_movimenti(user) -> bool:
    """Move movements to the right cash box or unit, on every box (DEC-462): the
    capigruppo and the group treasurer."""
    return not e_capo_in_attesa(user) and puo_gestire_quote(user)


def puo_cancellare_movimenti(user) -> bool:
    """Delete a movement made by mistake with its reversal (DEC-492): who moves them."""
    return puo_spostare_movimenti(user)


def puo_assegnare_parti_del_conto(user) -> bool:
    """Give a unit a part of the group's bank or PayPal account, or give it back (DEC-463):
    the group treasurer and the capigruppo."""
    return puo_spostare_movimenti(user)


def puo_registrare_movimenti(user, unita_id: int | None) -> bool:
    """On the movements of a unit (its cash box, or bank movements for it). Movements
    of the group as a whole: the group only."""
    if e_capo_in_attesa(user):
        return False
    if puo_gestire_casse(user):
        return True
    return unita_id is not None and unita_id in _unita_tesoreria(user)


def puo_registrare_in_cassa(user, cassa) -> bool:
    """Record on a box at all: its unit's keepers, the group; for the shared bank
    account, whoever keeps any unit (the movement then says which unit)."""
    if cassa.unita_id is not None:
        return puo_registrare_movimenti(user, cassa.unita_id)
    if cassa.tipo in ("BANCA", "PAYPAL"):
        return puo_gestire_casse(user) or bool(_unita_tesoreria(user))
    return puo_gestire_casse(user)


def unita_cassa_visibili(user) -> set[int] | None:
    """None = every unit (the Co.Ca.); otherwise the units of an R/S treasurer."""
    if e_capo_censito(user):
        return None
    return _unita_del_tesoriere(user)


def vede_saldo(user, cassa) -> bool:
    """The balance of a box, today's, the initial one and the counted ones: the Co.Ca. of
    every box; an R/S treasurer of their unit's, never of the group's accounts (DEC-586)."""
    unita = unita_cassa_visibili(user)
    return unita is None or (cassa.unita_id is not None and cassa.unita_id in unita)


def vede_rimborsi_ai_capi(user) -> bool:
    """Who was refunded an expense, for what, with which receipt: the Co.Ca.; an R/S treasurer
    sees only the amount (DEC-586), as they never see the expenses themselves (DEC-386)."""
    return e_capo_censito(user)


def puo_vedere_cassa(user) -> bool:
    visibili = unita_cassa_visibili(user)
    return visibili is None or bool(visibili)


def puo_unire_casse(user, unita: Unita) -> bool:
    """Unite or split the cash of two linked units (DEC-288): the capi unità of either,
    the capigruppo."""
    if e_capo_in_attesa(user) or unita.collegata_a_id is None:
        return False
    if e_capogruppo(user):
        return True
    return _ha_incarico(
        user, {RuoloIncarico.CAPO_UNITA}, unita_id__in={unita.pk, unita.collegata_a_id}
    )


def puo_registrare_spesa_anticipata(user, capo: Persona, unita_id: int | None) -> bool:
    """An active capo records their own expense; for another active capo, who may refund the
    expenses of that unit (DEC-587). Never an R/S treasurer."""
    if not e_capo_censito(user) or not _e_capo_attivo(capo):
        return False
    propria = persona_di(user)
    if propria is not None and propria.pk == capo.pk:
        return True
    return puo_rimborsare_spesa(user, unita_id)


def unita_dei_rimborsi(user) -> set[int] | None:
    """The expenses paid by capi the user may refund or reject (DEC-86, DEC-379): None = all
    of them, otherwise those of these units. They stay among capi: an R/S treasurer who is
    a ragazzo never sees them, nor does a capo not yet in BuonaStrada (DEC-386, DEC-123)."""
    if not e_capo_censito(user):
        return set()
    if puo_gestire_casse(user):
        return None
    return _unita_tesoreria(user)


def puo_rimborsare_spesa(user, unita_id: int | None) -> bool:
    unita = unita_dei_rimborsi(user)
    return unita is None or unita_id in unita


def puo_rimborsare_spese(user) -> bool:
    unita = unita_dei_rimborsi(user)
    return unita is None or bool(unita)


def chi_puo(persone, regola) -> list[Persona]:
    """Who, among `persone`, an email or a notification asking to do something may reach: an
    active account and `regola(user)`, the same rule that lets them do it (DEC-385)."""
    trovate: dict[int, Persona] = {}
    for p in persone:
        if p.utente_id and p.utente.is_active and regola(p.utente):
            trovate[p.pk] = p
    return list(trovate.values())


def da_avvisare_per_spesa(unita_id: int | None) -> list[Persona]:
    """Who is told of a new expense, only among those who may refund it (DEC-379, DEC-385):
    the unit's treasurers or else its capi unità; then, for an expense of the group too, the
    group's treasurers or else the capigruppo."""
    passi: list[tuple[RuoloIncarico, dict]] = [
        (RuoloIncarico.TESORIERE_GRUPPO, {}),
        (RuoloIncarico.CAPOGRUPPO, {}),
    ]
    if unita_id is not None:
        dell_unita = {"unita_id__in": _con_cassa_comune({unita_id})}
        passi = [
            (RuoloIncarico.TESORIERE_UNITA, dell_unita),
            (RuoloIncarico.CAPO_UNITA, dell_unita),
            *passi,
        ]
    for ruolo, dove in passi:
        incarichi = (
            Incarico.objects.attivi().filter(ruolo=ruolo, **dove).select_related("persona__utente")
        )
        possono = chi_puo(
            (i.persona for i in incarichi), lambda u: puo_rimborsare_spesa(u, unita_id)
        )
        if possono:
            return possono
    return []


def da_avvisare_per_paypal() -> list[Persona]:
    """Who is told of a payment PayPal contests or the app cannot record (DEC-533): the group
    treasurer and the capigruppo, all of them."""
    incarichi = (
        Incarico.objects.attivi()
        .filter(ruolo__in=(RuoloIncarico.TESORIERE_GRUPPO, RuoloIncarico.CAPOGRUPPO))
        .select_related("persona__utente")
    )
    return chi_puo((i.persona for i in incarichi), puo_gestire_quote)


def da_avvisare_per_crediti() -> list[Persona]:
    """A credit to hand back to who left the group (DEC-553): the same people."""
    return da_avvisare_per_paypal()


# --- Events and attendance (DEC-75, DEC-78) ---------------------------------------------------
# The family (or the adult member) says the member will not take part; the staff (the
# Co.Ca. for group events) may not invite a member, with a reason (DEC-137); attendance
# is marked by capi only (DEC-138).


def _staff_di_tutte(user, unita_ids) -> bool:
    unita_ids = set(unita_ids)
    if not unita_ids:
        return False
    return unita_ids <= _unita_servite(user)


def _delegato(user, squadriglia) -> bool:
    from apps.eventi.models import DelegaSquadriglia

    persona = persona_di(user)
    return (
        persona is not None
        and DelegaSquadriglia.objects.filter(
            squadriglia=squadriglia, persona=persona, revocata_il__isnull=True
        ).exists()
    )


def puo_creare_evento(
    user,
    livello: str,
    unita_ids=(),
    branca: str = "",
    squadriglia=None,
    tipo: str = "",
    cerchia: str = "TUTTI",
) -> bool:
    """DEC-75: group events the capigruppo; branch events the capi of that branch; unit
    events the unit staff; patrol events the CSQ or the reparto staff. The capigruppo
    may create any. The patrol's mission only the staff; a member delegated by the CSQ
    creates the patrol's meetings (DEC-139); the councils of one or more reparti
    (Consiglio Capi, Con.Ca.Vi., Alta Squadriglia) the staff of any of them (DEC-140)."""
    from apps.organizzazione.models import BRANCA_DEL_TIPO

    if livello == "ESTERNO":
        return False  # through apps.buonacaccia (puo_creare_evento_buonacaccia)
    if e_capogruppo(user):
        return True
    if cerchia == "GRUPPO":
        # A group meeting: any capo already in BuonaStrada (DEC-522).
        return tipo == "RIUNIONE" and e_capo_censito(user)
    if livello == "GRUPPO":
        return False
    if livello == "BRANCA":
        tipi = [t for t, b in BRANCA_DEL_TIPO.items() if b == branca]
        return _ha_incarico(user, STAFF_DI_UNITA, unita__tipo__in=tipi)
    if livello == "SQUADRIGLIA":
        if squadriglia is None:
            return False
        if e_staff(user, squadriglia.unita):
            return True
        if tipo == "MISSIONE":
            return False
        if squadriglie_guidate(user).filter(pk=squadriglia.pk).exists():
            return True
        return tipo == "RIUNIONE" and _delegato(user, squadriglia)
    if cerchia == "SCELTI":
        return not e_capo_in_attesa(user) and bool(_unita_servite(user))
    if cerchia != "TUTTI":
        return any(_staff_di_tutte(user, [u]) for u in unita_ids)
    return _staff_di_tutte(user, unita_ids)


def _unita_ids_evento(evento) -> list[int]:
    from apps.eventi.servizi import unita_coinvolte

    return list(unita_coinvolte(evento).values_list("pk", flat=True))


def puo_gestire_evento(user, evento) -> bool:
    """Change, cancel, invite or not: who could create it. A patrol event made by the
    CSQ is managed by the CSQ and the reparto staff."""
    if evento.livello == "ESTERNO":
        return puo_gestire_evento_buonacaccia(user, evento)
    if evento.cerchia in ("SCELTI", "GRUPPO"):
        # Who created it and the capigruppo (DEC-430, DEC-522).
        return e_capogruppo(user) or puo_gestire_selezionati(user, evento.creato_da_id)
    return puo_creare_evento(
        user,
        evento.livello,
        unita_ids=_unita_ids_evento(evento),
        branca=evento.branca,
        squadriglia=evento.squadriglia,
        tipo=evento.tipo,
        cerchia=evento.cerchia,
    )


def puo_gestire_selezionati(user, creatore_id: int | None) -> bool:
    """Who created the meeting, while a capo, and the capigruppo (DEC-430)."""
    if e_capogruppo(user):
        return True
    return creatore_id is not None and creatore_id == user.pk and e_capo_censito(user)


def persone_selezionabili(user):
    """Who may be chosen for a meeting (DEC-430): by the capigruppo every member; by the staff
    the ragazzi of their units, linked ones too, and every capo. Nobody else chooses."""
    attive = Appartenenza.objects.attive()
    if not e_capogruppo(user):
        servite = _unita_servite(user)
        if not servite or e_capo_in_attesa(user):
            return Persona.objects.none()
        attive = attive.filter(
            Q(ruolo=RuoloAppartenenza.CAPO) | Q(ruolo=RuoloAppartenenza.RAGAZZO, unita__in=servite)
        )
    return Persona.objects.filter(pk__in=attive.values("persona_id")).order_by("cognome", "nome")


def puo_segnare_presenze(user, evento) -> bool:
    """Capi only: the staff of the units involved; any capo at a group event. The CSQ
    marks the patrol's meetings (DEC-138). At the assembly the capigruppo or who they
    chose, whoever that is (DEC-326)."""
    if evento.cerchia == "SOCI":
        return e_capogruppo(user) or _segna_le_presenze(user, evento)
    if evento.cerchia == "SCELTI":
        return puo_gestire_evento(user, evento)
    if (
        evento.livello == "SQUADRIGLIA"
        and evento.tipo == "RIUNIONE"
        and squadriglie_guidate(user).filter(pk=evento.squadriglia_id).exists()
    ):
        return True
    if e_capo_in_attesa(user):
        return False
    if e_capogruppo(user):
        return True
    if evento.livello == "GRUPPO":
        return e_capo(user)
    return bool(set(_unita_ids_evento(evento)) & _unita_servite(user))


def puo_non_invitare(user, evento) -> bool:
    """The staff of the event; for a group event the Co.Ca. decides and a capogruppo
    records it."""
    if evento.livello == "ESTERNO":
        return False  # who takes part is decided on BuonaCaccia
    if evento.cerchia == "SCELTI":
        return False  # taken away from the list, with no reason (DEC-430)
    if evento.livello == "GRUPPO":
        return e_capogruppo(user)
    if evento.livello == "SQUADRIGLIA":
        return e_capogruppo(user) or e_staff(user, evento.squadriglia.unita)
    return puo_gestire_evento(user, evento)


def eventi_visibili(user):
    """The capi see every event; everyone else the events they or their children are
    involved in (invited, not taking part or not invited, with the reason). A staff
    meeting only who is invited, the staff of its units and the capigruppo (DEC-401); a
    meeting of people chosen who is invited, the parents of the minors invited, who created it
    and the capigruppo (DEC-430). Who left the group sees none, not even the past ones: one's
    own while an active member, the children's while they are; a parent who is not a member
    only the meetings the parents are invited to; the Co.Ca.'s and the staffs' only the capi
    (DEC-590)."""
    from apps.eventi.models import Evento

    if e_capo(user):
        if e_capogruppo(user):
            return Evento.objects.all()
        return Evento.objects.exclude(
            Q(cerchia="STAFF") & ~Q(pk__in=_riunioni_di_staff_visibili(user))
        ).exclude(Q(cerchia="SCELTI") & ~Q(pk__in=_selezionati_visibili(user)))
    figli = list(_figli_attivi(user))
    visibili = Q(partecipazioni__persona__in=_figli_attivi(user, "scheda"))
    propria = persona_di(user)
    if _socio_attivo(propria):
        visibili |= Q(partecipazioni__persona=propria)
    elif propria is not None and figli:
        visibili |= Q(partecipazioni__persona=propria, cerchia__in=("GENITORI", "SOCI"))
    # Of the Co.Ca. alone: with another unit it is also of that unit's members.
    con_altre = Evento.objects.filter(unita__in=Unita.objects.exclude(tipo=TipoUnita.COMUNITA_CAPI))
    della_coca = Evento.objects.filter(
        unita__tipo=TipoUnita.COMUNITA_CAPI, livello="UNITA", cerchia="TUTTI"
    ).exclude(pk__in=con_altre.values("pk"))
    return (
        Evento.objects.filter(visibili)
        .exclude(cerchia="STAFF")
        .exclude(livello="BRANCA", branca=Branca.COCA)
        .exclude(pk__in=della_coca.values("pk"))
        .exclude(Q(cerchia="SCELTI") & ~Q(pk__in=_selezionati_visibili(user)))
        .distinct()
    )


def _selezionati_visibili(user):
    from apps.eventi.models import Evento

    persone = [p.pk for p in _figli_attivi(user) if p.e_minorenne()]
    propria = persona_di(user)
    if _socio_attivo(propria):  # DEC-590
        persone.append(propria.pk)
    visibili = Q(partecipazioni__persona_id__in=persone)
    if e_capo_censito(user):
        visibili |= Q(creato_da_id=user.pk)
    return Evento.objects.filter(visibili, cerchia="SCELTI").values("pk")


def puo_vedere_serie(user, serie) -> bool:
    """A weekly series: every capo; of a staff or of people chosen, who sees one of its
    meetings (DEC-401, DEC-430)."""
    if not e_capo(user):
        return False
    if serie.cerchia not in ("STAFF", "SCELTI"):
        return True
    return eventi_visibili(user).filter(riunione_id=serie.pk).exists()


def _riunioni_di_staff_visibili(user):
    from apps.eventi.models import Evento

    persona = persona_di(user)
    invitato = Q(partecipazioni__persona=persona) if persona is not None else Q(pk__in=[])
    return (
        Evento.objects.filter(cerchia="STAFF")
        .filter(invitato | Q(unita__in=_unita_servite(user)))
        .values("pk")
    )


def puo_gestire_turni(user, unita: Unita) -> bool:
    """The turns and the sestiglie of a unit: its staff, also of the linked unit, and the
    capigruppo (DEC-312)."""
    if e_capo_in_attesa(user):
        return False
    return e_capogruppo(user) or e_staff(user, unita)


def puo_gestire_turni_gruppo(user) -> bool:
    """The turns that go round the units (DEC-406): the capigruppo and the capi of the
    Co.Ca. (not one still waiting for BuonaStrada, DEC-120)."""
    return e_capogruppo(user) or e_capo_censito(user)


def _segna_le_presenze(user, evento) -> bool:
    persona = persona_di(user)
    return persona is not None and evento.presenze_da_id == persona.pk


def puo_indicare_presenze(user, evento) -> bool:
    return evento.cerchia == "SOCI" and e_capogruppo(user)


def puo_gestire_soldi_evento(user, evento) -> bool:
    """The event's fee, one person's amount, the budget (DEC-585): the capi who manage the
    event, already in BuonaStrada. Never a CSQ for the patrol's events nor an R/S for the
    event they created."""
    return e_capo_censito(user) and puo_gestire_evento(user, evento)


def puo_annullare_evento(user, evento) -> bool:
    """Who manages it; with a fee only the capi, since cancelling the event cancels the fees
    still to pay (DEC-585): not the CSQ for a patrol's event."""
    from apps.quote.models import TipoQuota

    return puo_gestire_evento(user, evento) and (
        e_capo_censito(user) or not TipoQuota.objects.filter(evento=evento).exists()
    )


def puo_vedere_soldi_evento(user, evento) -> bool:
    """Who paid what, budget and accounts of an event: the Co.Ca. (DEC-92, DEC-585)."""
    return e_capo_censito(user)


def puo_vedere_partecipanti(user, evento) -> bool:
    """The whole list: the capi; a CSQ for their patrol's events; who marks the attendance
    of the assembly."""
    if e_capo(user) or _segna_le_presenze(user, evento):
        return True
    return (
        evento.squadriglia_id is not None
        and squadriglie_guidate(user).filter(pk=evento.squadriglia_id).exists()
    )


def vede_motivo_partecipazione(user, persona: Persona) -> bool:
    """Why a member was not invited or does not take part (DEC-137): the family and the capi
    already in BuonaStrada, never the CSQ, a capo in attesa or who marks the attendance."""
    if e_capo_censito(user):
        return True
    livello = _livello_personale(user, persona)
    if livello == LivelloAccesso.TUTORE:
        return genitori_vedono(persona, "scheda")
    return livello == LivelloAccesso.PROPRIO


def puo_vedere_tabella_partecipanti(user, evento) -> bool:
    """Soci and capi of the staff with their fees (DEC-452): who manages the event and the
    capigruppo, as the accounts; not a capo waiting for BuonaStrada; events only, not
    meetings nor BuonaCaccia events."""
    if evento.livello == "ESTERNO" or evento.tipo == "RIUNIONE":
        return False
    if e_capo_in_attesa(user) or not e_capo(user):
        return False
    return e_capogruppo(user) or puo_gestire_evento(user, evento)


def puo_stampare_quote_evento(user, evento) -> bool:
    """The PDF of who paid the event's fee (DEC-550), names of people not in the registry
    included: the capi who manage the event, whoever keeps the group's fees. Capi only (DEC-92),
    not one waiting for BuonaStrada; BuonaCaccia events too, never meetings."""
    if evento.tipo == "RIUNIONE" or not e_capo_censito(user):
        return False
    return puo_gestire_quote(user) or puo_gestire_evento(user, evento)


def puo_segnalare_assenza(user, persona: Persona, evento) -> bool:
    """The family of a minor, the adult member (and their parents while they still
    see their activities, DEC-26); the event's managers on their behalf. On BuonaCaccia
    a minor's registration is cancelled by the staff (DEC-144)."""
    if evento.livello == "ESTERNO":
        return puo_segnare_partecipazione_esterna(user, persona) and not persona.e_minorenne()
    if evento.cerchia in ("GENITORI", "SOCI"):
        return False  # nobody says whether they come: attendance is marked (DEC-325)
    livello = _livello_personale(user, persona)
    if livello == LivelloAccesso.PROPRIO:
        return not persona.e_minorenne()
    if livello == LivelloAccesso.TUTORE:
        return genitori_vedono(persona, "scheda")
    return puo_gestire_evento(user, evento)


def vede_note_genitori(user, evento) -> bool:
    """A mission's notes for the parents: the capi and the parents, never the ragazzi
    (DEC-139)."""
    if e_capo(user):
        return True
    figli = figli_visibili(user, "scheda")
    return evento.partecipazioni.filter(persona_id__in=figli).exists()


def puo_delegare(user, squadriglia) -> bool:
    """The CSQ chooses the delegate; the reparto staff may do it too (DEC-139, DEC-267)."""
    return squadriglie_guidate(user).filter(pk=squadriglia.pk).exists() or e_staff(
        user, squadriglia.unita
    )


def puo_scegliere_alta_squadriglia(user, reparto) -> bool:
    return e_capogruppo(user) or e_staff(user, reparto)


def squadriglie_delegate(user) -> list[int]:
    from apps.eventi.models import DelegaSquadriglia

    persona = persona_di(user)
    if persona is None:
        return []
    return list(
        DelegaSquadriglia.objects.filter(persona=persona, revocata_il__isnull=True).values_list(
            "squadriglia_id", flat=True
        )
    )


# --- Events on BuonaCaccia (DEC-144, DEC-158…DEC-164) --------------------------------------
# Only capi (for minors) and adults (for themselves) act on BuonaCaccia: the app keeps the
# staff's notebook. The management link deletes a registration without trace: only who
# manages it sees it (DEC-159).


def puo_gestire_iscrizione_buonacaccia(user, persona: Persona) -> bool:
    """A minor's registration, its link, deadlines, release form and the staff's
    presentation: the staff of the member's unit and the capigruppo (DEC-144, DEC-159)."""
    if e_capo_in_attesa(user):
        return False
    return e_capogruppo(user) or _staff_della_persona(user, persona)


def puo_segnare_partecipazione_esterna(user, persona: Persona) -> bool:
    """An adult member (R/S or capo) records their own participation; the staff of their
    unit and the capigruppo may do it for them (DEC-164). A parent who is not a member
    has no participation to record."""
    propria = persona_di(user)
    if propria is not None and propria.pk == persona.pk:
        return (
            not persona.e_minorenne()
            and Appartenenza.objects.attive().filter(persona=persona).exists()
        )
    return puo_gestire_iscrizione_buonacaccia(user, persona)


def puo_registrare_iscrizioni_buonacaccia(user) -> bool:
    """Who may record at least one registration: the capigruppo, the staff of a unit
    (DEC-158, DEC-389); the single one is `puo_gestire_iscrizione_buonacaccia`."""
    return not e_capo_in_attesa(user) and unita_da_approvare(user).exists()


def puo_scegliere_soci_buonacaccia(user) -> bool:
    """Who chooses the members alone allowed on a BuonaCaccia event and sees their names
    (DEC-520): the capi, who choose among every member of the group; not a capo still
    waiting for BuonaStrada (DEC-123)."""
    return e_capo(user) and not e_capo_in_attesa(user)


def puo_gestire_da_iscrivere(user) -> bool:
    """Who is to be registered on BuonaCaccia (DEC-565): every capo sees all of it, adds,
    takes away and records the outcome for anyone, also of other units; not a capo still
    waiting for BuonaStrada (DEC-123). The registration made stays with
    `puo_gestire_iscrizione_buonacaccia`, its management link too (DEC-159)."""
    return e_capo(user) and not e_capo_in_attesa(user)


def puo_creare_evento_buonacaccia(user) -> bool:
    """Who registers someone: the capi; an adult member for themself (DEC-164)."""
    if e_capo(user):
        return True
    propria = persona_di(user)
    return (
        propria is not None
        and not propria.e_minorenne()
        and Appartenenza.objects.attive().filter(persona=propria).exists()
    )


def puo_gestire_tipologie_buonacaccia(user) -> bool:
    """The types of BuonaCaccia events and their default constraints: every capo already in
    BuonaStrada, whatever their role (DEC-398, DEC-574)."""
    return e_capo_censito(user)


def puo_eliminare_riunione(user, evento) -> bool:
    """For good (DEC-413): who manages the meeting; with attendance or minutes only a
    capogruppo."""
    from apps.eventi.models import TipoEvento
    from apps.verbali.models import Verbale, VerbaleCollegato

    if evento.tipo != TipoEvento.RIUNIONE or not puo_gestire_evento(user, evento):
        return False
    con_dati = (
        evento.presenze.exists()
        or Verbale.objects.filter(evento=evento).exists()
        or VerbaleCollegato.objects.filter(evento=evento).exists()
    )
    return not con_dati or e_capogruppo(user)


def puo_gestire_evento_buonacaccia(user, evento) -> bool:
    """Everything of the event, its constraints, the event form, cancelling it: the
    capigruppo, the capo who created it, who manages one of its participants. Who created it
    and is not a capo: `puo_modificare_evento_buonacaccia` (DEC-585)."""
    if not getattr(user, "is_authenticated", False):
        return False
    if e_capogruppo(user) or (evento.creato_da_id == user.pk and e_capo_censito(user)):
        return True
    return any(
        puo_gestire_iscrizione_buonacaccia(user, p.persona)
        for p in evento.partecipazioni.select_related("persona")
    )


def puo_modificare_evento_buonacaccia(user, evento) -> bool:
    """Title, dates and page of the event: who manages it, and who created it while an active
    member, also an adult R/S (DEC-585)."""
    if puo_gestire_evento_buonacaccia(user, evento):
        return True
    propria = persona_di(user)
    return (
        propria is not None
        and evento.creato_da_id == user.pk
        and Appartenenza.objects.attive().filter(persona=propria).exists()
    )


def puo_vedere_iscrizione_buonacaccia(user, persona: Persona) -> bool:
    """Status, deadlines, answers and photo: the capi, the member, their parents
    (DEC-161; of an adult while they still see their activities, DEC-581)."""
    if e_capo_censito(user):
        return True
    livello = _livello_personale(user, persona)
    if livello == LivelloAccesso.TUTORE:
        return genitori_vedono(persona, "scheda")
    return livello == LivelloAccesso.PROPRIO


def puo_rispondere_scheda(user, persona: Persona) -> bool:
    """The participant with their own account, or a parent (DEC-161); the parents may
    always, not only when the child has no account (DEC-169). The same
    people send the signed release form (DEC-160). Never for an adult child (DEC-581)."""
    livello = _livello_personale(user, persona)
    if livello == LivelloAccesso.TUTORE:
        return persona.e_minorenne()
    return livello == LivelloAccesso.PROPRIO


def puo_scrivere_scheda(user, persona: Persona) -> bool:
    """Answers and photo: the family (puo_rispondere_scheda) and who manages the
    registration, e.g. copying a paper form for a family that does not use the app
    (DEC-169)."""
    return puo_rispondere_scheda(user, persona) or puo_gestire_iscrizione_buonacaccia(user, persona)


def lettura_di_famiglia(user, persona: Persona) -> bool:
    """The person or a parent reading what is about them: it does not go in the log of the
    readings (DEC-101, DEC-592), unless the app is used as them."""
    return _livello_personale(user, persona) != LivelloAccesso.NESSUNO


def vede_presentazione_buonacaccia(user) -> bool:
    """The staff's presentation of the participant: capi only (DEC-144, DEC-161)."""
    return e_capo_censito(user)


def puo_gestire_schede_buonacaccia(user) -> bool:
    """Event forms, reusable over the years: any capo (DEC-161)."""
    return e_capo(user) and not e_capo_in_attesa(user)


def puo_vedere_formazione_capi(user) -> bool:
    """The list of training camps for the Zona: the capigruppo (DEC-164)."""
    return e_capogruppo(user)


# --- Using the app as another user (DEC-167) -----------------------------------------------


def _impersonabili_dallo_staff(user) -> QuerySet[Persona]:
    """The ragazzi of the units the user serves and their parents, not capi."""
    capi = Appartenenza.objects.attive().filter(ruolo=RuoloAppartenenza.CAPO).values("persona_id")
    return _ragazzi_e_genitori_serviti(user).exclude(pk__in=capi)


def puo_impersonare_qualcuno(user) -> bool:
    """For the menu: a capo in BuonaStrada who is capogruppo, technical administrator or
    serves a unit."""
    if not e_capo_censito(user):
        return False
    return e_capogruppo(user) or e_amministratore(user) or _ha_incarico(user, STAFF_DI_UNITA)


def puo_impersonare(user, bersaglio) -> bool:
    """Act as the account `bersaglio`: the capigruppo anyone with an account; the technical
    administrators too, but never a capogruppo nor the group's AE (DEC-577); the staff of a
    unit its ragazzi and their parents. Always a capo already in BuonaStrada, so no data
    beyond what a capo sees (DEC-09, DEC-12)."""
    if not getattr(user, "is_authenticated", False) or bersaglio is None:
        return False
    if bersaglio.pk == user.pk or not bersaglio.is_active or not e_capo_censito(user):
        return False
    if bersaglio.email == EMAIL_VISIONE:  # the stand-in of DEC-528, nobody's account
        return False
    if e_capogruppo(user):
        return True
    if e_amministratore(user):
        return not e_capogruppo(bersaglio)
    if bersaglio.is_superuser or e_amministratore(bersaglio):
        return False
    return _impersonabili_dallo_staff(user).filter(utente=bersaglio).exists()


def impersonabili_senza_account(user) -> QuerySet[Persona]:
    """Who the user could act as if they had an account (DEC-572), only to say why the
    search does not offer them: for the capigruppo and the technical administrators the
    active members and their parents, for the staff its ragazzi and their parents."""
    from apps.anagrafica.models import RelazioneTutela

    if not puo_impersonare_qualcuno(user):
        return Persona.objects.none()
    if e_capogruppo(user) or e_amministratore(user):
        attivi = Appartenenza.objects.attive().values("persona_id")
        genitori = RelazioneTutela.objects.filter(minore_id__in=attivi).values("tutore_id")
        persone = Persona.objects.filter(Q(pk__in=attivi) | Q(pk__in=genitori))
        if not e_capogruppo(user):  # never as a capogruppo (DEC-577)
            persone = persone.exclude(
                pk__in=Incarico.objects.attivi()
                .filter(ruolo__in={RuoloIncarico.CAPOGRUPPO, RuoloIncarico.AE_GRUPPO})
                .values("persona_id")
            )
    else:
        persone = _impersonabili_dallo_staff(user)
    return persone.filter(utente=None)


# The account that stands in for a person without one while a capogruppo looks at the app
# as them (DEC-528): no password, an address nobody receives, never listed.
EMAIL_VISIONE = "visione@qdc.invalid"


def puo_vedere_come(user, persona: Persona | None = None) -> bool:
    """Look at the app as another person or role, view only: the capigruppo in office,
    never a capo waiting for BuonaStrada (DEC-528). Not as oneself."""
    if not (e_capogruppo(user) and e_capo_censito(user)):
        return False
    return persona is None or persona.pk != getattr(persona_di(user), "pk", None)


def puo_vedere_chi_vede_cosa(user) -> bool:
    """The page that says who reads and changes what (DEC-596): the capigruppo and the
    technical administrator, if a capo in BuonaStrada."""
    return e_capo_censito(user) and (e_capogruppo(user) or e_amministratore(user))


def puo_vedere_impersonazioni(user) -> bool:
    """The whole list of who used the app in someone else's place: the Co.Ca."""
    return e_capo_censito(user)


# --- Progressione Personale (DEC-09, DEC-13, DEC-15, DEC-16, DEC-41, DEC-61) ---------------


def _csq_di(user, persona: Persona) -> bool:
    """The user is CSQ of a patrol `persona` belongs to today."""
    return _membri_squadriglie(squadriglie_guidate(user)).filter(pk=persona.pk).exists()


def puo_vedere_progressione(user, persona: Persona) -> bool:
    """Every capo sees the whole PP of any ragazzo (DEC-09, DEC-41); the ragazzo their
    own (DEC-15); the parents (DEC-16; of an adult as chosen, DEC-26); the CSQ the mete,
    impegni, specialità and brevetti of their patrol (DEC-13)."""
    if e_capo_censito(user):
        return True
    livello = _livello_personale(user, persona)
    if livello == LivelloAccesso.PROPRIO:
        return True
    if livello == LivelloAccesso.TUTORE:
        return genitori_vedono(persona, "scheda")
    return _csq_di(user, persona)


def vede_mete_riservate(user, persona: Persona) -> bool:
    """A private meta: the ragazzo, the parents and the capi, never the CSQ (DEC-173)."""
    if e_capo_censito(user):
        return True
    livello = _livello_personale(user, persona)
    if livello == LivelloAccesso.TUTORE:
        return genitori_vedono(persona, "scheda")
    return livello == LivelloAccesso.PROPRIO


def vede_progressione_intera(user, persona: Persona) -> bool:
    """The whole Progressione: the ragazzo, the parents and the capi. The CSQ reads of their
    patrol only mete, impegni, specialità and brevetti E/G (DEC-13, DEC-588), plus what later
    decisions gave them: the badges told and not received (DEC-556), the current tappa in the
    patrol's list (DEC-564)."""
    return vede_mete_riservate(user, persona)


def vede_sintesi_passaggio(user) -> bool:
    """The summary written for the new capi at a passage: the capi already in BuonaStrada
    only, never the ragazzo, the parents or the CSQ, also for those already written
    (DEC-588)."""
    return e_capo_censito(user)


def vede_riservato_punto_strada(user, persona: Persona) -> bool:
    """What a rover or a scolta faced in confidence with the capi and the assistente
    ecclesiastico (V15): the R/S and the capi only, not the parents, even of a minor
    (DEC-180)."""
    if e_capo_censito(user):
        return True
    return _livello_personale(user, persona) == LivelloAccesso.PROPRIO


def puo_scrivere_voce_punto_strada(user, persona: Persona) -> bool:
    """Their own reading of a Punto della Strada: the rover or scolta only (DEC-188)."""
    return _livello_personale(user, persona) == LivelloAccesso.PROPRIO


def puo_gestire_progressione(user, persona: Persona) -> bool:
    """Sentiero, tappe, Promessa, badges, agreeing and validating: the staff of the
    person's unit (DEC-09: a capo writes for the unit they serve), linked units included
    (DEC-279)."""
    return _staff_della_persona(user, persona)


def puo_proporre_percorsi(user, persona: Persona) -> bool:
    """An E/G inserts their own mete and impegni, as drafts the staff agrees (DEC-15,
    DEC-61); a rover or a scolta the same with obiettivi and impegni (DEC-179); the
    staff too."""
    if puo_gestire_progressione(user, persona):
        return True
    return _livello_personale(user, persona) == LivelloAccesso.PROPRIO


def puo_proporre_competenza(user, persona: Persona) -> bool:
    """Specialità and brevetti E/G, to conquer or already conquered: the E/G their own,
    their CSQ (or who the staff treats as one, DEC-419) those of the patrol, never the
    VCSQ; it counts once the reparto staff confirms it (DEC-524). The staff records
    directly (`puo_gestire_progressione`)."""
    if _livello_personale(user, persona) == LivelloAccesso.PROPRIO:
        return True
    return _csq_di(user, persona)


def vede_distintivi_da_comunicare(user) -> bool:
    """What the staff decided and the ragazzo does not know yet (DEC-556): the capi, never the
    ragazzo, the parents or the CSQ."""
    return e_capo_censito(user)


def puo_segnalare_distintivi(user, persona: Persona) -> bool:
    """The CSQ, not the VCSQ, reports the specialità and brevetti conquered by the others of
    the patrol; the ragazzo reads them once the staff confirms (DEC-556)."""
    return _livello_personale(user, persona) == LivelloAccesso.NESSUNO and _csq_di(user, persona)


def puo_vedere_consegne_unita(user, unita: Unita) -> bool:
    """The badges to hand over in a unit (DEC-556): every capo, as the Progressione. Handing
    over and confirming is of the ragazzo's staff (`puo_gestire_progressione`)."""
    return e_capo_censito(user) and unita.tipo != TipoUnita.COMUNITA_CAPI


def puo_proporre_verifica(user, persona: Persona) -> bool:
    """Ask for a validation: the ragazzo, their CSQ (DEC-13, DEC-61), the staff."""
    if puo_proporre_percorsi(user, persona):
        return True
    return _csq_di(user, persona)


def puo_gestire_reparto_progressione(user, reparto: Unita) -> bool:
    """Imprese, posti d'azione and specialità di squadriglia: the reparto staff
    (DEC-09, DEC-65)."""
    return not e_capo_in_attesa(user) and e_staff(user, reparto)


# --- Imprese (DEC-65, DEC-187) ------------------------------------------------------------


def puo_creare_impresa(user, reparto: Unita, livello: str, squadriglia=None) -> bool:
    """The reparto staff any impresa; the CSQ the imprese of their own patrol."""
    if puo_gestire_reparto_progressione(user, reparto):
        return True
    return (
        livello == "SQUADRIGLIA"
        and squadriglia is not None
        and squadriglia.unita_id == reparto.pk
        and squadriglie_guidate(user).filter(pk=squadriglia.pk).exists()
    )


def puo_modificare_impresa(user, impresa) -> bool:
    """Title, dates and so on: the staff; the CSQ for their patrol's impresa."""
    if puo_gestire_reparto_progressione(user, impresa.reparto):
        return True
    return bool(
        impresa.squadriglia_id
        and squadriglie_guidate(user).filter(pk=impresa.squadriglia_id).exists()
    )


def puo_gestire_posti(user, impresa) -> bool:
    """Posti d'azione and their verification: who may change the impresa, and for a
    reparto or Alta Squadriglia impresa its Consiglio d'impresa until it ends."""
    if puo_modificare_impresa(user, impresa):
        return True
    persona = persona_di(user)
    return (
        persona is not None
        and not impresa.squadriglia_id
        and not impresa.finita
        and impresa.consiglio.filter(pk=persona.pk).exists()
    )


def imprese_visibili(user, reparto: Unita):
    """Any capo reads every impresa (DEC-09); a ragazzo only those they help run."""
    from apps.progressione.models import Impresa

    imprese = Impresa.objects.filter(reparto=reparto)
    if e_capo_censito(user):
        return imprese
    persona = persona_di(user)
    if persona is None:
        return imprese.none()
    return imprese.filter(
        Q(squadriglia__in=squadriglie_guidate(user)) | Q(consiglio=persona)
    ).distinct()


def reparto_imprese(user) -> int | None:
    """For a ragazzo: the reparto whose imprese page they may open (CSQ, or member of a
    Consiglio d'impresa still running)."""
    if e_capo_censito(user):
        return None
    guidata = squadriglie_guidate(user).first()
    if guidata is not None:
        return guidata.unita_id
    persona = persona_di(user)
    if persona is None:
        return None
    from django.utils import timezone

    impresa = (
        persona.consigli_impresa.filter(Q(al__isnull=True) | Q(al__gte=timezone.localdate()))
        .order_by("-dal")
        .first()
    )
    return impresa.reparto_id if impresa else None


def puo_gestire_unita_progressione(user, unita: Unita) -> bool:
    """The common tools of a unit's progression, such as the L/C stagione di caccia o di
    volo (DEC-66, DEC-183): its staff (DEC-09)."""
    return puo_gestire_reparto_progressione(user, unita)


def puo_gestire_passaggi(user, unita: Unita) -> bool:
    """A passage decided by the Co.Ca. (DEC-69) is prepared and executed by the staff of
    the unit the ragazzi leave or by a capogruppo (DEC-174)."""
    if e_capo_in_attesa(user):
        return False
    return e_capogruppo(user) or e_staff(user, unita)


# --- Notes and rules on the relationship with the minor (DEC-39, DEC-40, DEC-43) -------------


def _capo_pieno(user) -> bool:
    return e_capo_censito(user) and not e_capo_in_attesa(user)


def puo_scrivere_nota_staff(user, persona: Persona) -> bool:
    """The unit staff and the capigruppo (DEC-197)."""
    if e_capo_in_attesa(user):
        return False
    return e_capogruppo(user) or _staff_della_persona(user, persona)


def puo_scrivere_nota_csq(user, persona: Persona) -> bool:
    """The CSQ on the other members of their patrol (DEC-13, DEC-40)."""
    propria = persona_di(user)
    return (propria is None or propria.pk != persona.pk) and _csq_di(user, persona)


def _autore_in_servizio(user, nota) -> bool:
    """`user`, who wrote the note, still reads and changes it (DEC-589): a staff note while a
    capo of the group, whatever their unit is now; a CSQ's while in the reparto they were in
    when they wrote it ([da verificare]: the reparto of that day, the note does not keep it)."""
    if nota.tipo == "STAFF":
        return _capo_pieno(user)
    persona = persona_di(user)
    if persona is None:
        return False
    allora = Appartenenza.objects.attive(timezone.localdate(nota.creato_il)).filter(
        persona=persona, unita__tipo=TipoUnita.REPARTO
    )
    return (
        Appartenenza.objects.attive()
        .filter(
            persona=persona,
            ruolo=RuoloAppartenenza.RAGAZZO,
            unita__in=allora.values("unita_id"),
        )
        .exists()
    )


def note_visibili(user, persona: Persona):
    """The notes on `persona` the user may read: the Co.Ca. all of them (DEC-09); the
    ragazzo, the parents (of an adult as chosen, DEC-26) and the CSQ what was shared
    with them (DEC-39, DEC-40); the author their own while in service (DEC-589)."""
    from apps.note.models import Nota, TipoNota

    note = Nota.objects.filter(persona=persona)
    if _capo_pieno(user):
        return note
    proprie = note.filter(autore_id=getattr(user, "pk", None))
    filtro = Q(pk__in=[n.pk for n in proprie if _autore_in_servizio(user, n)])
    livello = _livello_personale(user, persona)
    if livello == LivelloAccesso.PROPRIO:
        filtro |= Q(visibile_ragazzo=True)
    elif livello == LivelloAccesso.TUTORE and genitori_vedono(persona, "scheda"):
        filtro |= Q(visibile_genitori=True)
    if _csq_di(user, persona):
        filtro |= Q(tipo=TipoNota.STAFF, visibile_csq=True)
    return note.filter(filtro)


def puo_modificare_nota(user, nota) -> bool:
    """Only the author changes or removes it (DEC-198), while in service; afterwards, or with
    the account gone, who writes the staff notes on that person: the unit's staff and the
    capigruppo. The author's name stays (DEC-589)."""
    if nota.autore_id is not None and _autore_in_servizio(nota.autore, nota):
        return nota.autore_id == getattr(user, "pk", None)
    return puo_scrivere_nota_staff(user, nota.persona)


def puo_cambiare_visibilita_nota(user, nota) -> bool:
    """The author; for a CSQ note also the staff (DEC-40)."""
    if puo_modificare_nota(user, nota):
        return True
    return nota.tipo == "CSQ" and puo_scrivere_nota_staff(user, nota.persona)


def puo_vedere_regole_rapporto(user, persona: Persona) -> bool:
    """For the Co.Ca. only, never the parents or the ragazzo (DEC-43, DEC-199)."""
    return _capo_pieno(user)


def puo_scrivere_regole_rapporto(user, persona: Persona) -> bool:
    """Transcribed from the signed form by the unit staff and the capigruppo (DEC-199)."""
    return puo_scrivere_nota_staff(user, persona)


# --- The ragazzo's file: photo, attachments, file per year (DEC-38, DEC-41, DEC-42) ---------


def puo_caricare_foto(user, persona: Persona) -> bool:
    """The parents of a minor, the adult member, the unit staff, the capigruppo
    (DEC-201): the same people who write the medical form."""
    return puo_modificare_sanitarie(user, persona)


def puo_vedere_foto(user, persona: Persona) -> bool:
    """The capi, the person, the parents (of an adult as chosen); never the other
    ragazzi (DEC-201)."""
    if _capo_pieno(user):
        return True
    livello = _livello_personale(user, persona)
    if livello == LivelloAccesso.PROPRIO:
        return True
    return livello == LivelloAccesso.TUTORE and genitori_vedono(persona, "scheda")


def vede_storico_foto(user, persona: Persona) -> bool:
    """The earlier photos: the capi (DEC-42)."""
    return _capo_pieno(user)


def puo_caricare_allegato_pp(user, persona: Persona) -> bool:
    """The staff and the ragazzo, while an active member (DEC-202)."""
    if puo_gestire_progressione(user, persona):
        return True
    return _livello_personale(user, persona) == LivelloAccesso.PROPRIO and _socio_attivo(persona)


def puo_vedere_fascicolo_anno(user, persona: Persona) -> bool:
    """The file of a year: the capi, the person, the parents; each section then asks its
    own rule (DEC-38, DEC-203)."""
    if _capo_pieno(user):
        return True
    return _livello_personale(user, persona) in (LivelloAccesso.PROPRIO, LivelloAccesso.TUTORE)


# --- The capi's file (DEC-47, DEC-134, DEC-206) ---------------------------------------------


def e_capo_persona(persona: Persona) -> bool:
    """Has been a capo of the group (a CAPO membership, today or before)."""
    return Appartenenza.objects.filter(persona=persona, ruolo=RuoloAppartenenza.CAPO).exists()


def puo_vedere_fascicolo_capo(user, persona: Persona) -> bool:
    """The capo themself and the whole Co.Ca. (DEC-206)."""
    if not e_capo_persona(persona):
        return False
    propria = persona_di(user)
    if propria is not None and propria.pk == persona.pk:
        return True
    return _capo_pieno(user)


def puo_scrivere_progetto_capo(user, persona: Persona) -> bool:
    """Only the capo: the capigruppo read it like the rest of the Co.Ca. (DEC-335)."""
    propria = persona_di(user)
    return propria is not None and propria.pk == persona.pk and e_capo_persona(persona)


def puo_modificare_fascicolo_capo(user, persona: Persona) -> bool:
    """Rebuilt years and training: the capo or a capogruppo (DEC-134, DEC-207)."""
    if not e_capo_persona(persona):
        return False
    propria = persona_di(user)
    if propria is not None and propria.pk == persona.pk:
        return True
    return e_capogruppo(user) and not e_capo_in_attesa(user)


def vede_percorso(user, persona: Persona) -> bool:
    """The scout path (DEC-287): the capi, the person themself, the parents of a minor."""
    propria = persona_di(user)
    if propria is not None and propria.pk == persona.pk:
        return True
    if _capo_pieno(user):
        return True
    return persona.e_minorenne() and tutelati(user).filter(pk=persona.pk).exists()


def puo_modificare_percorso(user, persona: Persona) -> bool:
    """Periods rebuilt by hand (DEC-287): a capo for themself, the capigruppo for anyone."""
    propria = persona_di(user)
    if propria is not None and propria.pk == persona.pk and e_capo(user):
        return True
    return e_capogruppo(user) and not e_capo_in_attesa(user)


def puo_gestire_fine_anno(user) -> bool:
    """Closing and reopening years, archiving, moving a file to another group: the
    capigruppo (DEC-45, DEC-44, DEC-46)."""
    return e_capogruppo(user) and not e_capo_in_attesa(user)


# --- Download and Progetto Educativo di Gruppo (DEC-341…DEC-344) ------------------------


def puo_caricare_documento(user) -> bool:
    """Every capo, for any unit; never the ragazzi (DEC-341)."""
    return e_capo(user) and not e_capo_in_attesa(user)


def puo_modificare_documento(user, documento) -> bool:
    """Who loaded it and the capigruppo."""
    if not puo_caricare_documento(user):
        return False
    return documento.autore_id == user.pk or e_capogruppo(user)


def documenti_visibili(user):
    """The capi see everything; the others what is addressed to them: parents of the whole
    group, ragazzi and parents of the units chosen; the parents of an adult as the adult decides
    (DEC-26, DEC-341). Never one past its last day, even before the daily cleaning; never anyone
    outside the group."""
    from apps.documenti.models import Documento
    from apps.documenti.servizi import documenti_scaduti

    documenti = Documento.objects.exclude(pk__in=documenti_scaduti(date.today()).values("pk"))
    if e_capo(user) and not e_capo_in_attesa(user):
        return documenti
    attive = Appartenenza.objects.attive().filter(ruolo=RuoloAppartenenza.RAGAZZO)
    persona = persona_di(user)
    da_ragazzo = (
        set(attive.filter(persona=persona).values_list("unita_id", flat=True)) if persona else set()
    )
    figli = figli_visibili(user, "scheda")
    da_genitore = set(attive.filter(persona__in=figli).values_list("unita_id", flat=True))
    scelta = Q(pk__in=[])
    # Parents of the group: a child who left does not count.
    if da_genitore:
        scelta |= Q(per_genitori=True)
    if da_ragazzo:
        scelta |= Q(unita_ragazzi=True, unita__in=da_ragazzo)
    if da_genitore:
        scelta |= Q(unita_genitori=True, unita__in=da_genitore)
    return documenti.filter(scelta).distinct()


def puo_gestire_peg(user) -> bool:
    """The capigruppo (DEC-343)."""
    return e_capogruppo(user) and not e_capo_in_attesa(user)


def puo_gestire_criteri(user) -> bool:
    """The admission criteria of the year: the capigruppo write them (DEC-355). Reading them
    asks nothing: they are public (DEC-357)."""
    return e_capogruppo(user) and not e_capo_in_attesa(user)


def puo_vedere_storico_peg(user) -> bool:
    """Members and parents; who is outside sees only the version in force, on the public page
    (DEC-343, DEC-344)."""
    if e_capo(user):
        return True
    persona = persona_di(user)
    if persona is not None and Appartenenza.objects.attive().filter(persona=persona).exists():
        return True
    figli = figli_visibili(user, "scheda")
    return Appartenenza.objects.attive().filter(persona__in=figli).exists()


# --- Notice board (DEC-03, DEC-218…DEC-220) -------------------------------------------


def puo_pubblicare_avviso(
    user, unita: Unita | None, destinatari: str | None = None, *, altra: Unita | None = None
) -> bool:
    """The unit staff for their unit, the capigruppo for the group and every unit; a
    notice for the Co.Ca. any capo (DEC-218). Never for a closed unit; with `altra`, for the
    two linked units together: it takes the right on both (DEC-546)."""
    from apps.bacheca.models import Destinatari

    if e_capo_in_attesa(user):
        return False
    if any(u is not None and (not u.attiva or u.archiviata_il) for u in (unita, altra)):
        return False
    if altra is not None and not puo_pubblicare_avviso(user, altra, destinatari):
        return False
    if destinatari == Destinatari.CAPI:
        return unita is None and e_capo(user)
    if e_capogruppo(user):
        return True
    return unita is not None and e_staff(user, unita)


def puo_modificare_avviso(user, avviso) -> bool:
    """The author, while a capo (DEC-589), and the capigruppo."""
    return e_capo_censito(user) and (avviso.autore_id == user.pk or e_capogruppo(user))


def avvisi_visibili(user, *, scaduti: bool = False):
    """The capi read every notice, the expired ones too when asked (the archive); a
    ragazzo the notices for the ragazzi of their unit or of the group; a parent those
    for the parents of their children's units (of an adult child while they still see
    their activities, DEC-26). Never an expired one, never one for the capi, never a draft
    or a scheduled one: those only the capi see (DEC-545)."""
    from apps.bacheca.models import Avviso, Destinatari

    oggi = date.today()
    avvisi = Avviso.objects.all()
    if e_capo(user):
        if scaduti:
            return avvisi
        return avvisi.filter(Q(scade_il__gte=oggi) | Q(pubblicato_il__isnull=True))
    attive = Appartenenza.objects.attive().filter(ruolo=RuoloAppartenenza.RAGAZZO)
    persona = persona_di(user)
    da_ragazzo = (
        set(attive.filter(persona=persona).values_list("unita_id", flat=True)) if persona else set()
    )
    figli = figli_visibili(user, "scheda")
    da_genitore = set(attive.filter(persona__in=figli).values_list("unita_id", flat=True))
    scelta = Q(pk__in=[])
    for unita, per in (
        (da_ragazzo, Destinatari.RAGAZZI),
        (da_genitore, Destinatari.GENITORI),
    ):
        if unita:
            scelta |= Q(destinatari__in=[Destinatari.FAMIGLIE, Destinatari.TUTTI, per]) & (
                Q(unita__in=unita) | Q(altra_unita__in=unita) | Q(unita__isnull=True)
            )
    return avvisi.filter(scelta, scade_il__gte=oggi, pubblicato_il__isnull=False)


def puo_gestire_estratto_conto(user) -> bool:
    """Loading the bank statement and confirming its lines: the group treasurer and
    the capigruppo (DEC-221)."""
    if e_capo_in_attesa(user):
        return False
    return e_capogruppo(user) or _ha_incarico(user, {RuoloIncarico.TESORIERE_GRUPPO})


def puo_configurare_carte(user) -> bool:
    """Which unit each debit card belongs to: the capigruppo (DEC-224)."""
    return e_capogruppo(user) and not e_capo_in_attesa(user)


# --- Carta di clan (DEC-227…DEC-229) -----------------------------------------------------


def _unita_ragazzo(persona: Persona | None) -> QuerySet:
    if persona is None:
        return Unita.objects.none()
    return Unita.objects.filter(
        pk__in=Appartenenza.objects.attive()
        .filter(persona=persona, ruolo=RuoloAppartenenza.RAGAZZO)
        .values("unita_id")
    )


def clan_letti_da(persona: Persona | None) -> set[int]:
    """The clans whose Carta a person reads: a rover or a scolta their clan, a novice
    every clan of the group, linked or not (DEC-228)."""
    clan: set[int] = set()
    for unita in _unita_ragazzo(persona):
        if unita.tipo == TipoUnita.CLAN_FUOCO:
            clan.add(unita.pk)
        elif unita.tipo == TipoUnita.NOVIZIATO:
            clan |= set(
                Unita.objects.filter(tipo=TipoUnita.CLAN_FUOCO, attiva=True).values_list(
                    "pk", flat=True
                )
            )
    return clan


def puo_vedere_carta_clan(user, unita: Unita) -> bool:
    """The versions in force: every capo, the rover, scolte and novices, their parents
    (of an adult while they still see their activities, DEC-26)."""
    if e_capo(user):
        return True
    if unita.pk in clan_letti_da(persona_di(user)):
        return True
    return any(unita.pk in clan_letti_da(figlio) for figlio in figli_visibili(user, "scheda"))


def puo_proporre_carta_clan(user, unita: Unita) -> bool:
    """A new version: a rover or a scolta of the clan (as a proposal), its staff and the
    capigruppo."""
    if puo_approvare_carta_clan(user, unita):
        return True
    return _unita_ragazzo(persona_di(user)).filter(pk=unita.pk).exists()


def puo_approvare_carta_clan(user, unita: Unita) -> bool:
    """Putting a version in force: the clan staff and the capigruppo."""
    if e_capo_in_attesa(user) or unita.tipo != TipoUnita.CLAN_FUOCO:
        return False
    return e_staff(user, unita) or e_capogruppo(user)


# --- Settings (DEC-248) ---------------------------------------------------------------------


def puo_modificare_impostazioni(user) -> bool:
    """Names, titles, footer, email templates: the capigruppo and the technical
    administrator (DEC-248)."""
    return e_capogruppo(user) or e_amministratore(user)


def puo_aggiornare_immagini_progressione(user) -> bool:
    """The images of the badges from the ScoutShop's site (DEC-557): the capigruppo and the
    technical administrator, by hand from the settings."""
    return e_capogruppo(user) or e_amministratore(user)


def puo_modificare_eta_branche(user) -> bool:
    """The ages of the branches for the table of the next years (DEC-532): the capigruppo
    and the technical administrator."""
    return e_capogruppo(user) or e_amministratore(user)


def vede_eta_future(user) -> bool:
    """The table of the ragazzi's ages in the next years (DEC-532): every capo, not a capo
    «in attesa»."""
    return e_capo(user) and not e_capo_in_attesa(user)


def puo_attivare_funzioni(user) -> bool:
    """Switching the optional features on and off: the capigruppo and the technical
    administrator (DEC-421)."""
    return e_capogruppo(user) or e_amministratore(user)


def puo_scegliere_destinatari_email(user) -> bool:
    """Which groups receive the emails: the capigruppo and the technical administrator
    (DEC-276)."""
    return e_capogruppo(user) or e_amministratore(user)


def puo_configurare_smtp(user) -> bool:
    """The SMTP server and its password: the technical administrator only (DEC-277)."""
    return e_amministratore(user)


def puo_provare_notifiche(user) -> bool:
    """A test notification to one's own devices: the technical administrator only (DEC-377)."""
    return e_amministratore(user)


def puo_gestire_email_di_prova(user) -> bool:
    """The email test mode and Mailpit: the technical administrator only (DEC-249)."""
    return e_amministratore(user)


def puo_aggiornare_server(user) -> bool:
    """The page «Aggiornamenti» and the update of the server: the technical administrator
    only (DEC-446)."""
    return e_amministratore(user)


def puo_aprire_pannello(user) -> bool:
    """The Django admin (DEC-12, DEC-166): the technical administrators and the accounts made
    from the command line."""
    return e_amministratore(user) or bool(
        getattr(user, "is_authenticated", False) and user.is_staff
    )


def puo_vedere_versioni_dispositivi(user) -> bool:
    """How many devices run each version of the app, counts only: the technical
    administrator (DEC-611)."""
    return e_amministratore(user)


def puo_gestire_manutenzione(user) -> bool:
    """Maintenance on and off, and getting in while it lasts: the technical administrator
    only (DEC-268)."""
    return e_amministratore(user)


def puo_sbloccare_accessi(user) -> bool:
    """Locks for too many wrong logins, by account and by address: the technical
    administrator only (DEC-269)."""
    return e_amministratore(user)


def vede_impostazioni(user) -> bool:
    """The settings page: also the group treasurer, for the payment link alone."""
    return puo_modificare_impostazioni(user) or puo_gestire_quote(user)


def unita_progressione(user) -> QuerySet[Unita]:
    """The Progressione personale entries of the PWA menu: the units the capo serves and
    those linked to them (DEC-242, DEC-279)."""
    return Unita.objects.filter(pk__in=_unita_servite(user)).exclude(tipo=TipoUnita.COMUNITA_CAPI)


def unita_distintivi_da_consegnare(user) -> list[Unita]:
    """The units whose badges the user hands over, with their sheet to print (DEC-559): the
    staff's, the linked ones included."""
    return [
        u
        for u in unita_progressione(user).select_related("collegata_a").order_by("pk")
        if puo_vedere_consegne_unita(user, u) and puo_gestire_reparto_progressione(user, u)
    ]


def altre_unita_progressione(user) -> QuerySet[Unita]:
    """The units a capo does not serve, to read their progression (DEC-381): every capo
    already reads it (DEC-09, DEC-41), not one still waiting for BuonaStrada (DEC-123)."""
    if not e_capo_censito(user):
        return Unita.objects.none()
    return (
        Unita.objects.filter(attiva=True, archiviata_il__isnull=True)
        .exclude(tipo=TipoUnita.COMUNITA_CAPI)
        .exclude(pk__in=_unita_servite(user))
    )


# --- Waiting list (DEC-256…DEC-263) ---------------------------------------------------------


def vede_lista_attesa(user) -> bool:
    """The Co.Ca. decides who joins: every capo, not one still waiting for BuonaStrada
    (DEC-259, DEC-123)."""
    return e_capo_censito(user) and not e_capo_in_attesa(user)


def puo_gestire_lista_attesa(user, unita: Unita | None = None) -> bool:
    """Put someone on the list, mark them contacted, enrol them: the capigruppo, and the
    staff of the unit concerned (any unit's staff when none is given) (DEC-258,
    DEC-261)."""
    if not vede_lista_attesa(user):
        return False
    if e_capogruppo(user):
        return True
    if unita is None:
        return _ha_incarico(user, STAFF_DI_UNITA)
    return e_staff(user, unita)


def puo_modificare_eta_unita(user, unita: Unita) -> bool:
    """The ages of a unit for the waiting list (DEC-260): its staff and the capigruppo."""
    return e_capogruppo(user) or e_staff(user, unita)


def puo_condividere_lista_attesa(user) -> bool:
    """«Invita nel gruppo» (DEC-304): anyone with an account, parents and ragazzi too.
    The link and the flyer carry nothing about who shares them."""
    return bool(user and user.is_authenticated and user.is_active)


def puo_modificare_volantino_attesa(user) -> bool:
    """The text of the waiting list flyer (DEC-304): the capigruppo."""
    return e_capogruppo(user)


# --- Totem names and the tribe (DEC-416) ------------------------------------------------

# From the reparto up, capi included.
TIPI_CON_TOTEM = (
    TipoUnita.REPARTO,
    TipoUnita.NOVIZIATO,
    TipoUnita.CLAN_FUOCO,
    TipoUnita.COMUNITA_CAPI,
)


def nella_tribu() -> QuerySet[Persona]:
    """The members who may carry a totem name: today in a reparto, noviziato, clan or the
    Co.Ca. Who left the group leaves the tribe too."""
    attive = Appartenenza.objects.attive().filter(unita__tipo__in=TIPI_CON_TOTEM)
    return Persona.objects.filter(pk__in=attive.values("persona_id"))


def puo_avere_totem(persona: Persona) -> bool:
    return nella_tribu().filter(pk=persona.pk).exists()


def _ha_totem(persona: Persona | None) -> bool:
    from apps.tribu.models import Totem

    return (
        persona is not None
        and Totem.objects.filter(persona=persona).exists()
        and puo_avere_totem(persona)
    )


def modifica_totem_attiva(persona: Persona | None) -> bool:
    """«Modifica totem» is on (DEC-418): the person may write their own totem name once."""
    from apps.tribu.models import ModificaTotem

    return (
        persona is not None
        and ModificaTotem.objects.filter(persona=persona).exists()
        and puo_avere_totem(persona)
    )


def vede_tribu(user) -> bool:
    """The «La mia tribù» entry: all the capi, even without a totem, the members who have
    one and who may write their own (DEC-418), who sees nothing in it until they have."""
    propria = persona_di(user)
    return (
        e_capo(user)
        or _ha_totem(propria)
        or modifica_totem_attiva(propria)
        or totem_dalla_cerimonia(propria)
    )


def vede_totem_altrui(user) -> bool:
    """The totem names of the tribe and their images: the capi and who has a totem."""
    return e_capo(user) or _ha_totem(persona_di(user))


def vede_di_chi_e_totem(user, persona: Persona) -> bool:
    """Whose totem it is: the capi always; who has a totem only for the capi, for oneself
    and for the members of one's own unit (with the unit linked to it)."""
    if e_capo(user):
        return True
    propria = persona_di(user)
    if propria is None or not _ha_totem(propria):
        return False
    if propria.pk == persona.pk:
        return True
    attive = Appartenenza.objects.attive()
    if attive.filter(persona=persona, ruolo=RuoloAppartenenza.CAPO).exists():
        return True
    mie = _con_collegate(attive.filter(persona=propria).values_list("unita_id", flat=True))
    return attive.filter(persona=persona, unita_id__in=mie).exists()


def vede_totem_persona(user, persona: Persona) -> bool:
    """The totem on the person's page: the capi, for whoever may have one; the person
    themself once they have one. Never the parents."""
    if e_capo(user):
        return puo_avere_totem(persona)
    propria = persona_di(user)
    return (
        propria is not None
        and propria.pk == persona.pk
        and (_ha_totem(persona) or modifica_totem_attiva(persona) or totem_dalla_cerimonia(persona))
    )


def puo_assegnare_totem(user, persona: Persona) -> bool:
    """The staff of the ragazzo's unit and the capigruppo; a capo's, the capigruppo."""
    if not puo_avere_totem(persona):
        return False
    if e_capogruppo(user):
        return True
    capo = (
        Appartenenza.objects.attive().filter(persona=persona, ruolo=RuoloAppartenenza.CAPO).exists()
    )
    return not capo and _staff_della_persona(user, persona)


def puo_scrivere_proprio_totem(user, persona: Persona) -> bool:
    """One's own totem name, once, while «Modifica totem» is on (DEC-418), or while marked by
    hand in the register of the totem ceremony without one (DEC-438)."""
    propria = persona_di(user)
    return (
        propria is not None
        and propria.pk == persona.pk
        and (modifica_totem_attiva(persona) or totem_dalla_cerimonia(persona))
    )


def totem_dalla_cerimonia(persona: Persona | None) -> bool:
    """Marked by hand in the register of the totem ceremony, with no totem name yet: may write
    their own, once (DEC-438). Only while the book is on."""
    from apps.cerimonie.models import PartecipazioneVoce
    from apps.impostazioni import funzioni
    from apps.tribu.models import Totem

    return (
        persona is not None
        and funzioni.attiva(funzioni.CERIMONIE)
        and PartecipazioneVoce.objects.filter(
            persona=persona, voce__cerimonia_del_totem=True
        ).exists()
        and not Totem.objects.filter(persona=persona).exists()
        and puo_avere_totem(persona)
    )


def tribu_della_cerimonia() -> QuerySet[Persona]:
    """Who lived the totem ceremony without being marked (DEC-438): who has a totem name or has
    «Modifica totem» on, while in the tribe; out again by themselves when both go."""
    from apps.tribu.models import ModificaTotem, Totem

    return nella_tribu().filter(
        Q(pk__in=Totem.objects.values("persona_id"))
        | Q(pk__in=ModificaTotem.objects.values("persona_id"))
    )


def _capo_con_totem(persona: Persona | None) -> bool:
    return (
        persona is not None
        and _ha_totem(persona)
        and Appartenenza.objects.attive()
        .filter(persona=persona, ruolo=RuoloAppartenenza.CAPO)
        .exists()
    )


def capi_con_totem() -> bool:
    """Some capo of the group already has a totem name."""
    from apps.tribu.models import Totem

    capi = Appartenenza.objects.attive().filter(ruolo=RuoloAppartenenza.CAPO)
    return Totem.objects.filter(
        persona__in=nella_tribu().filter(pk__in=capi.values("persona_id"))
    ).exists()


def puo_attivare_modifica_totem(user, persona: Persona) -> bool:
    """Who turns «Modifica totem» on and off, and alone sees it (DEC-418): any capo with a
    totem name, never for themself; while no capo has one, the capigruppo."""
    if not puo_avere_totem(persona):
        return False
    propria = persona_di(user)
    if propria is None or propria.pk == persona.pk or not e_capo(user):
        return False
    if _capo_con_totem(propria):
        return True
    return e_capogruppo(user) and not capi_con_totem()


def puo_caricare_immagine_totem(user, persona: Persona) -> bool:
    """Who has the totem, and who may assign it."""
    if not _ha_totem(persona):
        return False
    propria = persona_di(user)
    return (propria is not None and propria.pk == persona.pk) or puo_assegnare_totem(user, persona)


def immagine_totem_da_approvare(user) -> bool:
    """A ragazzo's image waits for a capo; a capo's does not."""
    return not e_capo(user)


def puo_moderare_immagini_totem(user) -> bool:
    """Approve, refuse or take away an image: any capo already in BuonaStrada (DEC-574)."""
    return e_capo_censito(user)


def puo_modificare_tutela(user) -> bool:
    """The text and the policy of «A chi rivolgersi» (DEC-457): the capigruppo."""
    return e_capogruppo(user) and not e_capo_in_attesa(user)


def puo_modificare_tribu(user) -> bool:
    """The description of the tribe, in the settings: the capigruppo (the ceremony is in the
    book of ceremonies since DEC-437)."""
    return e_capogruppo(user)


# --- Ceremonies and traditions (DEC-437) ----------------------------------------------------
# Every endpoint first asks `impostazioni.funzioni.richiedi` (DEC-421): off, nothing exists.


def voci_visibili(user):
    """The entries of the book one reads: every capo of the Co.Ca. all of them, with a
    provisional code and trainees too; a ragazzo/a, while an active member, those whose
    conditions they meet, those they were added to by hand and those whose register they are
    in (maintainer, 27/11); the parents as such never."""
    from apps.anagrafica.compleanni import soci_attivi
    from apps.cerimonie.condizioni import segni_di, vale
    from apps.cerimonie.models import VoceLibro

    if e_capo(user):
        return VoceLibro.objects.all()
    persona = persona_di(user)
    if persona is None or not soci_attivi().filter(pk=persona.pk).exists():
        return VoceLibro.objects.none()
    segni = segni_di([persona.pk]).get(persona.pk, set())
    per_condizioni = [
        v.pk
        for v in VoceLibro.objects.exclude(condizioni=[]).only("pk", "condizioni")
        if vale(v.condizioni, segni)
    ]
    # The tribe lived the totem ceremony (DEC-438), who entered the Alta Squadriglia its entry
    # ceremony; the antechamber reads none of the Alta Squadriglia's entries (DEC-439).
    from apps.cerimonie.servizi import ingressi_vissuti, voci_dell_anticamera

    tribu = Q(cerimonia_del_totem=True) if _vissuta_dalla_tribu(persona) else Q(pk__in=[])
    ingressi = Q(pk__in=ingressi_vissuti([persona.pk]).get(persona.pk, set()))
    return (
        VoceLibro.objects.filter(
            Q(aggiunti=persona)
            | Q(partecipazioni__persona=persona)
            | Q(pk__in=per_condizioni)
            | tribu
            | ingressi
        )
        .exclude(pk__in=voci_dell_anticamera(persona))
        .distinct()
    )


def _vissuta_dalla_tribu(persona: Persona) -> bool:
    return tribu_della_cerimonia().filter(pk=persona.pk).exists()


def vede_registro_voce(user, voce) -> bool:
    """The register of who lived an entry: every capo; a participant, the others of the same
    entry (it is read on the entry, so they read the entry too)."""
    if e_capo(user):
        return True
    persona = persona_di(user)
    if persona is None:
        return False
    if voce.cerimonia_del_totem and _vissuta_dalla_tribu(persona):
        return True
    from apps.cerimonie.servizi import entrati_nell_alta

    if persona.pk in entrati_nell_alta(voce):
        return True
    return voce.partecipazioni.filter(persona=persona).exists()


def segnabili_nel_registro(user):
    """Who may be marked in an entry's register: the active ragazzi/e and capi (maintainer,
    27/11), for who writes entries."""
    from apps.anagrafica.compleanni import soci_attivi

    if not puo_scrivere_voci(user):
        return Persona.objects.none()
    return soci_attivi().order_by("cognome", "nome")


def lettori_delle_condizioni(condizioni, aggiunti_ids, voce=None, alta_id=None):
    """The ragazzi/e who would read an entry with these conditions and these people added by
    hand, today, with who is in its register: the preview for who writes it (DEC-437). The
    capi read it anyway. `alta_id`: an entry of that Alta Squadriglia, which its antechamber
    does not read (DEC-439, DEC-440)."""
    from apps.cerimonie.condizioni import segni_di, vale
    from apps.cerimonie.servizi import entrati_nell_alta
    from apps.eventi.models import MembroAltaSquadriglia

    anticamera = set(
        MembroAltaSquadriglia.objects.in_anticamera()
        .filter(alta_id=alta_id)
        .values_list("persona_id", flat=True)
    )
    candidati = [p for p in aggiungibili_alle_voci_tutti() if p.pk not in anticamera]
    segni = segni_di(p.pk for p in candidati)
    aggiunti = set(aggiunti_ids)
    if voce is not None:
        aggiunti |= set(voce.partecipazioni.values_list("persona_id", flat=True))
        if voce.cerimonia_del_totem:
            aggiunti |= set(tribu_della_cerimonia().values_list("pk", flat=True))
        aggiunti |= set(entrati_nell_alta(voce))
    return [p for p in candidati if p.pk in aggiunti or vale(condizioni, segni.get(p.pk, set()))]


def unita_per_voci(user) -> QuerySet[Unita]:
    """The units whose entries one writes: those one serves on the staff (linked ones too),
    every active unit for the capigruppo. A capo still waiting for BuonaStrada writes none, as
    for the other staff checks (DEC-123)."""
    unita = Unita.objects.filter(attiva=True, archiviata_il__isnull=True)
    if e_capogruppo(user):
        return unita
    if e_capo_in_attesa(user):
        return Unita.objects.none()
    return unita.filter(pk__in=_unita_servite(user))


def puo_scrivere_voci(user) -> bool:
    """Writing some entry: the capigruppo (the group's and every unit's), the staffs."""
    return e_capogruppo(user) or unita_per_voci(user).exists()


def puo_scrivere_voce(user, voce) -> bool:
    """An entry of the group or the Co.Ca.: the capigruppo; of units, the Alta Squadriglia, the
    Consiglio capi, the Consiglio degli Anziani: also the staff of one of its units (linked
    units too); of patrols: also the staff of one of their reparti (DEC-438)."""
    if e_capogruppo(user):
        return True
    return bool(unita_della_voce(voce) & set(unita_per_voci(user).values_list("pk", flat=True)))


def unita_della_voce(voce) -> set[int]:
    """The units whose staff writes an entry: its own, or its patrols' reparti (DEC-438)."""
    from apps.cerimonie.models import AmbitoVoce

    if voce.pk is None:
        return set()
    if voce.ambito == AmbitoVoce.SQUADRIGLIE:
        return set(voce.squadriglie.values_list("unita_id", flat=True))
    if voce.ambito == AmbitoVoce.ALTA_SQUADRIGLIA:
        # Its Alta Squadriglia's reparti (DEC-440).
        return set(voce.alta.reparti()) if voce.alta_id else set()
    if voce.ambito in (AmbitoVoce.GRUPPO, AmbitoVoce.COCA):
        return set()
    return set(voce.unita.values_list("pk", flat=True))


def alte_per_voci(user):
    """The open Alte Squadriglie whose entries one writes: of the reparti one serves, every one
    for the capigruppo (DEC-440)."""
    from apps.eventi.models import AltaSquadriglia

    aperte = AltaSquadriglia.objects.filter(chiusa_il__isnull=True).select_related(
        "reparto__collegata_a"
    )
    if e_capogruppo(user):
        return aperte
    return aperte.filter(reparto__in=unita_per_voci(user))


def squadriglie_per_voci(user) -> QuerySet[Squadriglia]:
    """The active patrols whose entries one writes: those of the reparti one serves (DEC-438)."""
    return Squadriglia.objects.filter(attiva=True, unita__in=unita_per_voci(user))


def aggiungibili_alle_voci(user):
    """Who may be added by hand to an entry: the active ragazzi/e of the whole group (a
    passage's tradition reaches who is in another unit); the capi read everything anyway."""
    if not puo_scrivere_voci(user):
        return Persona.objects.none()
    return aggiungibili_alle_voci_tutti()


def aggiungibili_alle_voci_tutti():
    """The active ragazzi/e of the group, capi left out."""
    from apps.anagrafica.compleanni import soci_attivi

    ragazzi = Appartenenza.objects.attive().filter(ruolo=RuoloAppartenenza.RAGAZZO)
    capi = Appartenenza.objects.attive().filter(ruolo=RuoloAppartenenza.CAPO)
    return (
        soci_attivi()
        .filter(pk__in=ragazzi.values("persona_id"))
        .exclude(pk__in=capi.values("persona_id"))
        .order_by("cognome", "nome")
    )


# --- Birthdays (DEC-417) --------------------------------------------------------------------


def _unita_del_ragazzo(persona: Persona | None) -> set[int]:
    """The units a ragazzo/a is in today, with the units linked to them (DEC-279)."""
    if persona is None:
        return set()
    attive = Appartenenza.objects.attive().filter(persona=persona, ruolo=RuoloAppartenenza.RAGAZZO)
    return _con_collegate(attive.values_list("unita_id", flat=True))


def _nelle_unita(unita_ids) -> QuerySet[Persona]:
    """Who is in these units: their members and the capi of their staff."""
    membri = Appartenenza.objects.attive().filter(unita_id__in=unita_ids).values("persona_id")
    staff = (
        Incarico.objects.attivi()
        .filter(ruolo__in=STAFF_DI_UNITA, unita_id__in=unita_ids)
        .values("persona_id")
    )
    return Persona.objects.filter(Q(pk__in=membri) | Q(pk__in=staff))


def riceve_compleanni(user) -> bool:
    """Birthdays are for the ragazzi/e and the capi, never for the parents as such."""
    from apps.anagrafica.compleanni import soci_attivi

    if e_capo(user):
        return True
    persona = persona_di(user)
    return bool(_unita_del_ragazzo(persona)) and soci_attivi().filter(pk=persona.pk).exists()


def compleanni_visibili(user) -> QuerySet[Persona]:
    """The calendar's birthdays: every capo, with a provisional code too, sees the whole group;
    a ragazzo/a who is in their units, staff included."""
    from apps.anagrafica.compleanni import soci_attivi

    if not riceve_compleanni(user):
        return Persona.objects.none()
    if e_capo(user):
        return soci_attivi()
    unita = _unita_del_ragazzo(persona_di(user))
    return soci_attivi().filter(pk__in=_nelle_unita(unita).values("pk"))


def puo_modificare_auguri(user) -> bool:
    """The text of the birthday wishes (DEC-435): the capigruppo and the technical
    administrator."""
    return e_capogruppo(user) or e_amministratore(user)


def compleanni_notificati(user) -> QuerySet[Persona]:
    """The day's notification: a capo only for the units they serve (linked ones too) and the
    Co.Ca.; a ragazzo/a as in the calendar. Never one's own birthday."""
    from apps.anagrafica.compleanni import soci_attivi

    if not riceve_compleanni(user):
        return Persona.objects.none()
    if e_capo(user):
        coca = (
            Appartenenza.objects.attive().filter(ruolo=RuoloAppartenenza.CAPO).values("persona_id")
        )
        unita = _nelle_unita(_unita_servite(user)).values("pk")
        elenco = soci_attivi().filter(Q(pk__in=coca) | Q(pk__in=unita))
    else:
        elenco = compleanni_visibili(user)
    return elenco.exclude(utente=user)


# --- Babbo Natale segreto (DEC-422) ---------------------------------------------------------
# Every endpoint first asks `impostazioni.funzioni.richiedi` (DEC-421): off, nothing exists.


def vede_abbinamenti_in_admin(user) -> bool:
    """Who gives a gift to whom in the Django admin (DEC-436): the technical administrator
    alone, read only, while the feature is on; for who cannot get into the app."""
    from apps.impostazioni import funzioni

    return (
        bool(getattr(user, "is_active", False))
        and e_amministratore(user)
        and funzioni.attiva(funzioni.BABBO_NATALE)
    )


def puo_organizzare_scambi(user) -> bool:
    """Creating exchanges: the staff of a unit for their unit, the capigruppo for anyone, the
    CSQ (or who the staff treats as one, DEC-419) for their patrol (DEC-529)."""
    return e_capogruppo(user) or bool(_unita_servite(user)) or squadriglie_guidate(user).exists()


def unita_per_scambi(user) -> QuerySet[Unita]:
    """The units an exchange may belong to: those the staff serves (linked ones too); every
    active unit for the capigruppo, who may also make one for the whole group."""
    unita = Unita.objects.filter(attiva=True, archiviata_il__isnull=True)
    if e_capogruppo(user):
        return unita
    return unita.filter(pk__in=_unita_servite(user))


def puo_gestire_scambio(user, scambio) -> bool:
    """Changing an exchange, drawing, resending: the staff of its unit (or of the unit linked
    to it) and the capigruppo; one of the whole group only the capigruppo. Never seeing who
    gives a gift to whom (DEC-422)."""
    if e_capogruppo(user):
        return True
    if scambio.unita_id is not None and scambio.unita_id in _unita_servite(user):
        return True
    # A patrol's exchange: its CSQ, never the VCSQ (DEC-529).
    return (
        scambio.squadriglia_id is not None
        and squadriglie_guidate(user).filter(pk=scambio.squadriglia_id).exists()
    )


def membri_della_squadriglia(squadriglia: Squadriglia) -> QuerySet[Persona]:
    """Today's members of one patrol."""
    return _membri_squadriglie(Squadriglia.objects.filter(pk=squadriglia.pk))


def scambio_del_csq(user, scambio) -> bool:
    """Managed only as the patrol's CSQ, not as staff or capogruppo: a participant like the
    others, who never learns any gift (DEC-529)."""
    if e_capogruppo(user):
        return False
    return not (scambio.unita_id is not None and scambio.unita_id in _unita_servite(user))


def candidati_scambio(user, scambio) -> QuerySet[Persona]:
    """Who may be added: members of the group, ragazzi and capi, never only parents. The staff
    chooses among the members and the staff of the exchange's unit and the unit linked to it;
    the capigruppo among everyone."""
    attive = Appartenenza.objects.attive()
    if e_capogruppo(user):
        return Persona.objects.filter(pk__in=attive.values("persona_id"))
    if scambio.unita_id is None or not puo_gestire_scambio(user, scambio):
        return Persona.objects.none()
    if scambio_del_csq(user, scambio):
        # The CSQ: only the members of the patrol (DEC-529).
        return membri_della_squadriglia(scambio.squadriglia)
    unita = _con_collegate({scambio.unita_id})
    staff = Incarico.objects.attivi().filter(ruolo__in=STAFF_DI_UNITA, unita_id__in=unita)
    return Persona.objects.filter(
        Q(pk__in=attive.filter(unita_id__in=unita).values("persona_id"))
        | Q(pk__in=staff.values("persona_id"), appartenenze__in=attive)
    ).distinct()


def regali_da_fare(user) -> QuerySet:
    """The participants whose gift this user may read (DEC-422): oneself and, for a parent,
    the children taking part; drawn exchanges only, until a month after the delivery. Never
    to someone using the app as another user (DEC-167): the caller checks that."""
    from apps.babbonatale.models import VISIBILE_DOPO, Partecipante

    persona = persona_di(user)
    if persona is None:
        return Partecipante.objects.none()
    persone = [persona.pk, *figli_visibili(user, "scheda").values_list("pk", flat=True)]
    return Partecipante.objects.filter(
        persona_id__in=persone,
        scambio__estratto_il__isnull=False,
        scambio__consegna_il__gte=date.today() - VISIBILE_DOPO,
    ).select_related("scambio", "persona", "a_chi")


def vede_babbo_natale(user) -> bool:
    """The menu entry: who may organise, and who takes part (or whose child does) while it
    is shown (DEC-422). The caller checks the feature is on (DEC-421)."""
    return puo_organizzare_scambi(user) or regali_da_fare(user).exists()


# --- Privacy of the members (DEC-447) --------------------------------------------------------


def _e_capo_attivo(persona: Persona) -> bool:
    return (
        Appartenenza.objects.attive().filter(persona=persona, ruolo=RuoloAppartenenza.CAPO).exists()
    )


def puo_fissare_scadenza_privacy(user) -> bool:
    """The deadline of the year for the privacy (DEC-455): the capigruppo."""
    return e_capogruppo(user) and not e_capo_in_attesa(user)


def puo_gestire_privacy(user, persona: Persona) -> bool:
    """Marks the privacy filled in on BuonaStrada and checks the signed forms: the staff of
    the member's unit (linked units too) and the capigruppo; a capo's, the capigruppo only.
    Never a capo still waiting for BuonaStrada (DEC-123)."""
    if e_capo_in_attesa(user):
        return False
    if e_capogruppo(user):
        return True
    if _e_capo_attivo(persona):
        return False
    unita = set(_unita_della_persona(persona).values_list("unita_id", flat=True))
    return bool(unita & _unita_servite(user))


def compila_privacy(user, persona: Persona) -> bool:
    """Who fills in and uploads a member's privacy form (DEC-447): the adult member
    themself; for a minor, any parent with parental responsibility; and who manages it
    (paper forms brought to the staff). A capo does it online (DEC-458): only who manages it
    opens their page, to read it."""
    if puo_gestire_privacy(user, persona):
        return True
    if Appartenenza.objects.attive().filter(persona=persona, ruolo=RuoloAppartenenza.CAPO).exists():
        return False
    from apps.iscrizioni.models import DA_COMPLETARE, RichiestaIscrizione

    # Who asked to join from the app, while the request is to complete (DEC-573): a suspended
    # one too, which hides the member from the family until it is completed (DEC-127).
    if RichiestaIscrizione.objects.filter(
        persona=persona, utente=user, stato__in=DA_COMPLETARE
    ).exists():
        return True
    if persona.e_minorenne():
        return tutelati(user).filter(pk=persona.pk).exists()
    return persona_di(user) == persona


def puo_vedere_modulistica_privacy(user) -> bool:
    """The blank forms: every capo; changing them, the capigruppo (DEC-447)."""
    return e_capo(user) and not e_capo_in_attesa(user)


def puo_cambiare_moduli_privacy(user) -> bool:
    """Replacing the AGESCI forms with the group's own, and back (DEC-447)."""
    return e_capogruppo(user) and not e_capo_in_attesa(user)


# --- ScoutShop orders (DEC-485) -------------------------------------------------------------


def puo_chiedere_shop(user, persona: Persona | None) -> bool:
    """Parents ask for their minor children, adult members for themselves; never a minor.
    `persona` None = a unit's own request (DEC-497): not the families' to touch."""
    propria = persona_di(user)
    if propria is None or persona is None:
        return False
    if propria.pk == persona.pk:
        return not persona.e_minorenne()
    return persona.e_minorenne() and tutelati(user).filter(pk=persona.pk).exists()


def unita_shop(user) -> set[int] | None:
    """The units whose requests the user handles: None = all (the capigruppo); otherwise
    the units the user serves on the staff (linked ones included)."""
    if e_capo_in_attesa(user):
        return set()
    if e_capogruppo(user):
        return None
    return _unita_servite(user)


def puo_gestire_shop(user, unita_id: int | None) -> bool:
    unita = unita_shop(user)
    return unita is None or (unita_id is not None and unita_id in unita)


def puo_chiedere_per_unita_shop(user, unita_id: int | None) -> bool:
    """What a unit needs (DEC-497): its staff, the capigruppo; `unita_id` None = the group's
    own, the capigruppo only."""
    return puo_gestire_shop(user, unita_id)


def puo_gestire_kit_shop(user, unita_id: int | None) -> bool:
    """A unit's kit: its staff and the capigruppo; a branch's or the group's kit
    (`unita_id` None): the capigruppo only (DEC-498)."""
    return puo_gestire_shop(user, unita_id)


def puo_chiudere_shop(user) -> bool:
    """Closing the ScoutShop for an update and reopening it (DEC-504): who manages it, the
    staffs and the capigruppo; they also keep using it while closed."""
    unita = unita_shop(user)
    return unita is None or bool(unita)


def puo_aggiornare_catalogo_shop(user) -> bool:
    """One catalog for the group, kept by the staffs and the capigruppo."""
    unita = unita_shop(user)
    return unita is None or bool(unita)


def puo_usare_deposito_shop(user) -> bool:
    """The stocks of the ScoutShop items (DEC-543): every capo does everything in every one, the
    group's and the units'. Never the families, who are not told of them."""
    return e_capo(user) and not e_capo_in_attesa(user)


def chiede_allo_shop(user) -> bool:
    """For the menu: an adult member, or a parent of a minor member."""
    propria = persona_di(user)
    if propria is None:
        return False
    soci = Appartenenza.objects.attive().values("persona_id")
    if not propria.e_minorenne() and Appartenenza.objects.attive().filter(persona=propria).exists():
        return True
    return any(p.e_minorenne() for p in tutelati(user).filter(pk__in=soci))
