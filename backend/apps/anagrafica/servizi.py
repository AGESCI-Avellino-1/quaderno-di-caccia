"""Domain services for people. Views, API and imports call these, never the ORM ad hoc."""

from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from .models import (
    CAMPI_BUONASTRADA,
    CAMPO_USCITA,
    STATI_APERTI,
    Appartenenza,
    ContatoreCodiceProvvisorio,
    CorrezioneAnagrafica,
    Persona,
    RelazioneTutela,
    RuoloAppartenenza,
    StatoCorrezione,
)


def fratelli(persona: Persona) -> QuerySet[Persona]:
    """Members who share at least one guardian with `persona` (DEC-33).

    Guardians are identified by their Persona record, which imports deduplicate by
    codice fiscale, so 'same guardian' means 'same codice fiscale'.
    """
    tutori = persona.tutori.values_list("tutore_id", flat=True)
    return Persona.objects.filter(tutori__tutore_id__in=tutori).exclude(pk=persona.pk).distinct()


# --- Provisional codice socio (DEC-122) ------------------------------------------------
# A member who joins from the app has no codice socio until the group enters them in
# BuonaStrada: they get 9 followed by a zero-padded progressive, 10 digits in all.
# Real codes have about 7 digits, so the two never clash; the import replaces the
# provisional code with the real one (found by codice fiscale): BuonaStrada wins.


def codice_fiscale_valido(codice: str) -> bool:
    """Format only (16 characters, letters and digits in their places): BuonaStrada
    checks it for real when the member is entered."""
    import re

    return bool(
        re.fullmatch(
            r"[A-Z]{6}[0-9LMNPQRSTUV]{2}[A-Z][0-9LMNPQRSTUV]{2}[A-Z][0-9LMNPQRSTUV]{3}[A-Z]",
            codice or "",
        )
    )


def e_codice_provvisorio(codice: str | None) -> bool:
    return bool(codice) and len(codice) == 10 and codice.startswith("9") and codice.isdigit()


def livello_formazione(persona: Persona) -> int | None:
    """A capo's training level: BuonaStrada's; a capo still with a provisional code is by
    definition a tirocinante, level 1, until BuonaStrada brings one (DEC-399)."""
    if persona.livello_formazione is not None:
        return persona.livello_formazione
    return 1 if e_codice_provvisorio(persona.codice_socio) else None


def scrivi_codice_socio(persona: Persona, codice: str, chi: Persona | None) -> None:
    """BuonaStrada's real code, written by a capogruppo before an export brings it
    (DEC-443): from now on it counts as the real one everywhere, and a capo is no longer
    «in attesa». Only digits, at most 10, never a provisional code, nobody else's."""
    codice = (codice or "").strip()
    if not codice.isdigit() or len(codice) > 10:
        raise ValidationError("Il codice socio ha solo cifre, al massimo 10.")
    if e_codice_provvisorio(codice):
        raise ValidationError("Questo è un codice provvisorio: scrivi quello di BuonaStrada.")
    altro = Persona.objects.filter(codice_socio=codice).exclude(pk=persona.pk).first()
    if altro is not None:
        raise ValidationError(f"Il codice socio {codice} è già di {altro.nome} {altro.cognome}.")
    persona.codice_socio = codice
    persona.codice_socio_a_mano_il = timezone.now()
    persona.codice_socio_a_mano_da = chi
    # The real code makes the go-ahead of DEC-400 pointless, as the import does.
    persona.abilitato_come_censito_il = None
    persona.abilitato_come_censito_da = None
    persona.save(
        update_fields=[
            "codice_socio",
            "codice_socio_a_mano_il",
            "codice_socio_a_mano_da",
            "abilitato_come_censito_il",
            "abilitato_come_censito_da",
            "aggiornato_il",
        ]
    )


@transaction.atomic
def nuovo_codice_provvisorio() -> str:
    contatore, _ = ContatoreCodiceProvvisorio.objects.select_for_update().get_or_create(pk=1)
    contatore.ultimo += 1
    contatore.save(update_fields=["ultimo"])
    return f"9{contatore.ultimo:09d}"


# --- Corrections to BuonaStrada data (DEC-31) ---------------------------------------


def come_testo(valore) -> str:
    """How a field value is stored in a correction (dates in ISO format, None empty)."""
    return "" if valore is None else str(valore)


def da_testo(campo: str, testo: str):
    """The field value back from its stored text."""
    field = Persona._meta.get_field(campo)
    if testo == "":
        return None if field.null else ""
    return field.to_python(testo)


def _valida(persona: Persona, campo: str) -> None:
    """Field validation (format, choices, uniqueness of the codice fiscale) only: the
    rest of the record comes from BuonaStrada and is not the user's to fix here."""
    altri = [f.name for f in Persona._meta.fields if f.name != campo]
    persona.full_clean(exclude=altri)


EMAIL_NON_USABILE = (
    "Questa email non si può usare: controlla di averla scritta bene, oppure indicane un'altra."
)


class EmailGiaUsata(ValidationError):
    """Told only to the capi: anyone else would learn who is in the registry."""


@transaction.atomic
def correggi_campo(
    persona: Persona, campo: str, valore, richiesta_da=None, modulo_firmato_il: date | None = None
):
    """Apply a correction to a BuonaStrada-owned field and track it (DEC-31).

    `valore` may be text from the API: it is converted to the field type and validated
    (ValidationError). A second correction of the same field updates the open one and
    needs forwarding again; going back to BuonaStrada's value withdraws it. Returns the
    open correction, or None when nothing is left to forward. `modulo_firmato_il`: the
    signed form a consent comes from (DEC-582), kept also when nothing is to forward.
    """
    if campo not in CAMPI_BUONASTRADA:
        raise ValidationError(f"Il campo {campo} non è gestito da BuonaStrada.")
    if isinstance(valore, str):
        valore = da_testo(campo, valore.strip())
    persona = Persona.objects.select_for_update().get(pk=persona.pk)
    attuale = getattr(persona, campo)
    if come_testo(attuale) == come_testo(valore):
        raise ValidationError("Il valore è uguale a quello attuale.")
    setattr(persona, campo, valore)
    _valida(persona, campo)
    valore = getattr(persona, campo)  # normalised by full_clean
    if (
        campo == "email"
        and valore
        and Persona.objects.exclude(pk=persona.pk).filter(email__iexact=valore).exists()
    ):
        # One email per person, so each may have an account (DEC-116, DEC-490).
        raise EmailGiaUsata(
            "Questa email è già di un'altra persona: ogni account ha bisogno di un'email sua."
        )

    aperta = CorrezioneAnagrafica.objects.filter(
        persona=persona, campo=campo, stato__in=STATI_APERTI
    ).first()
    if aperta is not None and aperta.valore_precedente == come_testo(valore):
        # Back to what BuonaStrada has: nothing to forward.
        if modulo_firmato_il is None:
            aperta.delete()
        else:
            aperta.valore_precedente = come_testo(attuale)
            aperta.valore_corretto = come_testo(valore)
            aperta.richiesta_da = richiesta_da
            aperta.modulo_firmato_il = modulo_firmato_il
            recepisci_correzione(aperta)
        correzione = None
    elif aperta is not None:
        aperta.valore_corretto = come_testo(valore)
        aperta.richiesta_da = richiesta_da
        aperta.modulo_firmato_il = modulo_firmato_il
        aperta.stato = StatoCorrezione.IN_ATTESA
        aperta.inoltrata_il = aperta.inoltrata_da = aperta.segnalata_il = None
        aperta.save()
        correzione = aperta
    else:
        correzione = CorrezioneAnagrafica.objects.create(
            persona=persona,
            campo=campo,
            valore_precedente=come_testo(attuale),
            valore_corretto=come_testo(valore),
            richiesta_da=richiesta_da,
            modulo_firmato_il=modulo_firmato_il,
        )
    persona.save(update_fields=[campo, "aggiornato_il"])
    return correzione


def inoltra_correzione(correzione: CorrezioneAnagrafica, utente) -> None:
    """A capogruppo sent it to the regional office (DEC-31)."""
    if correzione.stato != StatoCorrezione.IN_ATTESA:
        raise ValidationError("Questa correzione non è da inoltrare.")
    correzione.stato = StatoCorrezione.INOLTRATA
    correzione.inoltrata_il = timezone.now()
    correzione.inoltrata_da = utente
    correzione.save()


@transaction.atomic
def scarta_correzione(correzione: CorrezioneAnagrafica, utente, motivo: str) -> None:
    """A capogruppo discards it: the previous value comes back (DEC-129)."""
    if not correzione.aperta:
        raise ValidationError("Questa correzione è già chiusa.")
    correzione.stato = StatoCorrezione.SCARTATA
    correzione.motivo_scarto = motivo.strip()
    correzione.chiusa_il = timezone.now()
    correzione.chiusa_da = utente
    correzione.full_clean()
    correzione.save()
    persona = correzione.persona
    if correzione.campo == CAMPO_USCITA:
        # Discarding an exit recorded in the app undoes it (DEC-420).
        from .uscita import annulla

        uscita = getattr(correzione, "uscita", None)
        if uscita is not None and uscita.annullata_il is None:
            annulla(uscita, utente, dalla_correzione=True)
        return
    setattr(persona, correzione.campo, da_testo(correzione.campo, correzione.valore_precedente))
    persona.save(update_fields=[correzione.campo, "aggiornato_il"])


def supera_correzione(correzione: CorrezioneAnagrafica) -> None:
    """At import time BuonaStrada's value was chosen over the app's (DEC-130):
    the correction closes, whoever made it sees it on the person page."""
    correzione.stato = StatoCorrezione.SUPERATA
    correzione.chiusa_il = timezone.now()
    correzione.save()


def recepisci_correzione(correzione: CorrezioneAnagrafica) -> None:
    """The import found the corrected value in BuonaStrada (DEC-31)."""
    correzione.stato = StatoCorrezione.RECEPITA
    correzione.chiusa_il = timezone.now()
    correzione.save()


# --- Phones within the patrol (DEC-13, DEC-115) ---------------------------------


def genitori_con_telefono(persona: Persona) -> QuerySet[Persona]:
    """Parents and legal guardians with parental responsibility and a mobile number:
    the only numbers a child may share in the patrol (DEC-115)."""
    return Persona.objects.filter(
        tutele__minore=persona, tutele__responsabilita_genitoriale=True
    ).exclude(cellulare="")


def telefono_di_famiglia(persona: Persona) -> Persona | None:
    """The parent whose mobile is shared by all their children without one."""
    return (
        genitori_con_telefono(persona)
        .filter(telefono_per_i_figli=True)
        .order_by("cognome", "nome")
        .first()
    )


def telefono_in_squadriglia(persona: Persona) -> tuple[str, Persona | None]:
    """The number the patrol uses for `persona` and, if it is a parent's, whose.

    BuonaStrada counts when it has the child's mobile (minors need not have one, and
    below R/S it cannot be entered); otherwise the parent chosen for this child, then
    the parent chosen for the whole family; otherwise no number
    (DEC-115). Hiding is not applied here: the CSQ sees the number anyway.
    """
    if persona.cellulare:
        return persona.cellulare, None
    genitore = persona.telefono_squadriglia_da
    if genitore is None or not genitore.cellulare:
        genitore = telefono_di_famiglia(persona)
    if genitore is not None:
        return genitore.cellulare, genitore
    return "", None


def _per_tutti_i_figli(persona: Persona, genitore: Persona, gestibile) -> bool:
    """The parent's mobile for every child of theirs without a phone. True when it becomes the
    family number: only if whoever chooses may do it for all of them, and for all the children
    of the other parents who stop being it; otherwise it is written on the children they may
    manage, one by one, leaving a different choice already made for a child (DEC-580)."""

    def figli_di(chi: Persona) -> list[Persona]:
        return list(Persona.objects.filter(tutori__tutore=chi).distinct())

    figli = figli_di(genitore)
    altri = Persona.objects.filter(tutele__minore__in=figli, telefono_per_i_figli=True).exclude(
        pk=genitore.pk
    )
    altri = list(altri.distinct())
    coinvolti = {f.pk: f for f in [*figli, *(f for altro in altri for f in figli_di(altro))]}
    if all(gestibile(f) for f in coinvolti.values()):
        for altro in altri:
            altro.telefono_per_i_figli = False
            altro.save(update_fields=["telefono_per_i_figli", "aggiornato_il"])
        genitore.telefono_per_i_figli = True
        genitore.save(update_fields=["telefono_per_i_figli", "aggiornato_il"])
        return True
    for figlio in figli:
        if (
            figlio.pk != persona.pk
            and figlio.telefono_squadriglia_da_id is None
            and gestibile(figlio)
        ):
            figlio.telefono_squadriglia_da = genitore
            figlio.save(update_fields=["telefono_squadriglia_da", "aggiornato_il"])
    return False


@transaction.atomic
def imposta_telefono_squadriglia(
    persona: Persona,
    genitore: Persona | None,
    nascosto: bool,
    per_tutti_i_figli: bool = False,
    gestibile=lambda figlio: True,
) -> None:
    """`per_tutti_i_figli`: the parent's mobile also for their other children without one,
    among those whoever chooses may manage (`gestibile`)."""
    genitori = genitori_con_telefono(persona)
    if genitore is not None and not genitori.filter(pk=genitore.pk).exists():
        raise ValidationError("Si può scegliere solo il cellulare di un genitore o tutore.")
    if (
        per_tutti_i_figli
        and genitore is not None
        and _per_tutti_i_figli(persona, genitore, gestibile)
    ):
        genitore = None  # the family number applies
    persona.telefono_squadriglia_da = genitore
    persona.telefono_squadriglia_nascosto = nascosto
    persona.save(
        update_fields=["telefono_squadriglia_da", "telefono_squadriglia_nascosto", "aggiornato_il"]
    )


# --- Phone numbers into the phone's contacts (DEC-302) ----------------------------------


def internazionale(numero: str) -> str:
    """+39 for a number with no international prefix, as the buttons of the PWA do."""
    cifre = "".join(c for c in numero if c.isdigit() or c == "+")
    if cifre.startswith("+"):
        return "+" + cifre[1:].replace("+", "")
    if cifre.startswith("00"):
        return "+" + cifre[2:]
    return "+39" + cifre


def _testo_vcard(valore: str) -> str:
    return valore.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", " ")


def _chi_e_in_rubrica(persona: Persona) -> str:
    """Capo, then ragazzo with their unit, then parent, else socio (DEC-361)."""
    appartenenze = Appartenenza.objects.attive().filter(persona=persona)
    if appartenenze.filter(ruolo=RuoloAppartenenza.CAPO).exists():
        return "Capo"
    ragazzo = (
        appartenenze.filter(ruolo=RuoloAppartenenza.RAGAZZO)
        .select_related("unita")
        .order_by("-data_inizio")
        .first()
    )
    if ragazzo is not None:
        # Type and name, the code only for a unit with no name: the one place without it
        # (DEC-361, kept by DEC-408).
        unita = ragazzo.unita
        return f"{unita.nome_tipo} {unita.nome.strip() or unita.codice}".strip()
    return "Genitore" if persona.tutele.exists() else "Socio"


def vcard(contatti: list[tuple[Persona, list[tuple[str, str, str]]]]) -> str:
    """A vCard 3.0 file: name, numbers and who the person is in the group (DEC-302, DEC-361).
    `contatti` pairs each person with (number, kind, note) for each number: kind CELL or
    VOICE (a landline), the note saying whose it is when it is a parent's."""
    from apps.impostazioni.models import Impostazioni

    gruppo = Impostazioni.carica().nome_del_gruppo()
    righe = []
    for persona, numeri in contatti:
        righe += [
            "BEGIN:VCARD",
            "VERSION:3.0",
            f"N:{_testo_vcard(persona.cognome)};{_testo_vcard(persona.nome)};;;",
            f"FN:{_testo_vcard(f'{persona.nome} {persona.cognome}')}",
        ]
        righe.append(f"ORG:{_testo_vcard(f'{gruppo} - {_chi_e_in_rubrica(persona)}')}")
        righe += [f"TEL;TYPE={tipo}:{internazionale(numero)}" for numero, tipo, _ in numeri]
        note = [nota for _, _, nota in numeri if nota]
        if note:
            righe.append(f"NOTE:{_testo_vcard(' · '.join(note))}")
        righe.append("END:VCARD")
    return "\r\n".join(righe) + "\r\n"


def unita_delle_persone(persone) -> dict[int, str]:
    """The unit next to a name where a person is chosen from a list, to tell namesakes apart
    (DEC-395): one query; a capo is in the Co.Ca.; nobody's unit for who has none."""
    from apps.organizzazione.models import TipoUnita

    ids = [p.pk for p in persone]
    trovate: dict[int, list[str]] = {}
    for a in Appartenenza.objects.attive().filter(persona_id__in=ids).select_related("unita"):
        nome = "Co.Ca." if a.unita.tipo == TipoUnita.COMUNITA_CAPI else str(a.unita)
        elenco = trovate.setdefault(a.persona_id, [])
        if nome not in elenco:
            elenco.append(nome)
    return {pk: ", ".join(nomi) for pk, nomi in trovate.items()}


def figli_attivi(ids) -> dict[int, list[str]]:
    """The first names of the active children (in a unit today) of each parent, to tell
    parents apart next to their name (DEC-448). One query."""
    trovati: dict[int, list[str]] = {}
    relazioni = (
        RelazioneTutela.objects.filter(tutore_id__in=list(ids))
        .filter(minore__in=Appartenenza.objects.attive().values("persona_id"))
        .select_related("minore")
        .order_by("minore__data_nascita", "minore__nome")
    )
    for r in relazioni:
        elenco = trovati.setdefault(r.tutore_id, [])
        if r.minore.nome not in elenco:
            elenco.append(r.minore.nome)
    return trovati


def accessi(ids: list[int]) -> dict[int, dict]:
    """How each person gets into the app (DEC-450): an active account, a valid invitation (and
    until when), an expired one, or never invited (and whether there is an email to invite)."""
    from django.utils import timezone

    from apps.accounts.models import Invito

    persone = Persona.objects.filter(pk__in=ids).select_related("utente")
    ultimi: dict[int, Invito] = {}
    for invito in Invito.objects.filter(persona_id__in=ids).order_by("creato_il"):
        ultimi[invito.persona_id] = invito
    adesso = timezone.now()
    risultato = {}
    for p in persone:
        invito = ultimi.get(p.pk)
        if p.utente_id and p.utente.is_active:
            stato = {"accesso": "ACCOUNT"}
        elif invito is not None and invito.usato_il is None and invito.scadenza > adesso:
            stato = {"accesso": "INVITATO", "invito_valido_fino_al": invito.scadenza}
        elif invito is not None:
            stato = {"accesso": "SCADUTO"}
        else:
            stato = {"accesso": "MAI", "senza_email": not p.email}
        risultato[p.pk] = stato
    return risultato


def con_unita(persone, **altri) -> list[dict]:
    """People for a list to choose from: id, name, surname, unit (DEC-395) and, for a
    parent, the active children (DEC-448)."""
    persone = list(persone)
    unita = unita_delle_persone(persone)
    figli = figli_attivi(p.pk for p in persone)
    return [
        {
            "id": p.pk,
            "nome": p.nome,
            "cognome": p.cognome,
            "unita": unita.get(p.pk, ""),
            "figli": figli.get(p.pk, []),
            **{campo: getattr(p, campo) for campo in altri.get("campi", ())},
        }
        for p in persone
    ]
