"""The audit log and personal data (DEC-583).

- Values of special categories never enter it: `campi_riservati` masks them, so the log
  keeps who, when and which field, not what was written.
- After the erasure of a person nothing readable about them stays in it: `di_persona`
  finds the entries of everything that was theirs, rows deleted long ago included;
  `togli_nomi` takes the names out of the entries of what stays (accounts, lists).

Models are imported inside the functions: apps.py uses this module while loading."""

import re
from collections import defaultdict

from django.db import models
from django.db.models import Q, TextField
from django.db.models.functions import Cast

RISERVATO = "(valore riservato)"
CANCELLATO = "(dato cancellato)"
_LOTTO = 500


def riservato(valore: str) -> str:
    """The mask of auditlog: always the same, also for an empty value, so not even whether
    there was something shows."""
    return RISERVATO


def campi_riservati(modello, in_chiaro: tuple[str, ...] = (), solo: tuple[str, ...] = ()) -> dict:
    """The arguments of `auditlog.register` for a model of a special category: every field
    masked but the links to other records, the timestamps and `in_chiaro`, so a field added
    later is masked until someone decides otherwise. With `solo`, only those are."""
    nomi = list(solo) or [
        f.name
        for f in modello._meta.concrete_fields
        if not (f.primary_key or f.is_relation)
        and f.name not in {"creato_il", "aggiornato_il", *in_chiaro}
    ]
    return {"mask_fields": nomi, "mask_callable": f"{__name__}.riservato"}


# --- Erasure --------------------------------------------------------------------------------


def _voci_con_chiave(modello, campo: str, ids: set[str]) -> set[str]:
    """The ids of the records of `modello`, deleted ones included, that in the audit log
    point to one of `ids` with `campo`: a creation and a deletion hold every field."""
    from auditlog.models import LogEntry

    testi = list(ids)
    righe = LogEntry.objects.get_for_model(modello).filter(
        Q(**{f"changes__{campo}__0__in": testi}) | Q(**{f"changes__{campo}__1__in": testi})
    )
    return set(righe.values_list("object_pk", flat=True))


def chiavi(modello, campo: str, ids: set[str]) -> set[str]:
    """Those still there and those deleted. Keys as text: some are not numbers (devices)."""
    vivi = modello._base_manager.filter(**{f"{campo}__in": ids}).values_list("pk", flat=True)
    return {str(pk) for pk in vivi} | _voci_con_chiave(modello, campo, ids)


def _figli(modello):
    """(model, field) of what belongs to a record of `modello`: it goes with it, or keeps it
    from going. A link that is only emptied (SET_NULL) is a mention, not a belonging."""
    from auditlog.registry import auditlog

    for relazione in modello._meta.related_objects:
        if relazione.many_to_many or relazione.on_delete is models.SET_NULL:
            continue
        # The parent who consented to an invitation: it is the child's.
        if relazione.field.name == "consenso_genitore_da":
            continue
        if auditlog.contains(relazione.related_model):
            yield relazione.related_model, relazione.field.name


def di_persona(persona, *, fermati_a: frozenset[str]) -> dict:
    """model -> keys of everything that is or was the person's, in depth: the medicines of a
    medical form rewritten since, the notes already removed. Not below `fermati_a` (labels):
    they are the group's accounts. Asked before erasing, while the links are still there."""
    from auditlog.registry import auditlog

    from apps.iscrizioni.models import RichiestaIscrizione

    trovati = defaultdict(set)
    da_vedere = [(type(persona), {str(persona.pk)})]
    # Theirs, though the link is only emptied when the person goes.
    da_vedere.append(
        (RichiestaIscrizione, chiavi(RichiestaIscrizione, "persona", {str(persona.pk)}))
    )
    if persona.utente_id:
        da_vedere.append((type(persona.utente), {str(persona.utente_id)}))
    while da_vedere:
        modello, ids = da_vedere.pop()
        nuovi = ids - trovati[modello]
        if not nuovi:
            continue
        trovati[modello] |= nuovi
        if modello._meta.label in fermati_a or not auditlog.contains(modello):
            continue
        for figlio, campo in _figli(modello):
            da_vedere.append((figlio, chiavi(figlio, campo, nuovi)))
    return {m: i for m, i in trovati.items() if i}


def togli_voci(trovati: dict, *, tranne: frozenset[str]) -> None:
    """The entries of those records go, but for the models in `tranne` (labels)."""
    from auditlog.models import LogEntry

    for modello, ids in trovati.items():
        if modello._meta.label not in tranne:
            LogEntry.objects.get_for_model(modello).filter(object_pk__in=ids).delete()


def valori_passati(oggetto, campi: tuple[str, ...]) -> dict[str, set[str]]:
    """The values those fields of an object have or had, from the audit log."""
    from auditlog.models import LogEntry

    valori = {c: {str(getattr(oggetto, c) or "")} for c in campi}
    for changes in LogEntry.objects.get_for_object(oggetto).values_list("changes", flat=True):
        for campo in campi:
            coppia = (changes or {}).get(campo)
            if isinstance(coppia, list):
                valori[campo] |= {str(v) for v in coppia}
    return {c: {v.strip() for v in vv} - {"", "None", RISERVATO} for c, vv in valori.items()}


def riserva_campo(oggetto, campo: str) -> None:
    """One field's values out of the history of an object that stays."""
    from auditlog.models import LogEntry

    voci = list(LogEntry.objects.get_for_object(oggetto).filter(changes__has_key=campo))
    for voce in voci:
        voce.changes[campo] = [RISERVATO, RISERVATO]
    LogEntry.objects.bulk_update(voci, ["changes"], batch_size=_LOTTO)


def _modello_di_ricerca(parole: set[str]) -> re.Pattern:
    """Whole words only: a short surname must not cut another word in two."""
    ordinate = sorted(parole, key=len, reverse=True)
    return re.compile(rf"(?<!\w)(?:{'|'.join(re.escape(p) for p in ordinate)})(?!\w)", re.I)


def _pulisci(valore, ricerca: re.Pattern):
    if isinstance(valore, str):
        return ricerca.sub(CANCELLATO, valore)
    if isinstance(valore, list):
        return [_pulisci(v, ricerca) for v in valore]
    if isinstance(valore, dict):
        return {k: _pulisci(v, ricerca) for k, v in valore.items()}
    return valore


def togli_parole(righe, campi: tuple[str, ...], parole: set[str]) -> int:
    """Replace `parole` in those fields (text or JSON) of a queryset; how many changed.
    Written with `bulk_update`: no signal, no new entry in the audit log."""
    if not parole:
        return 0
    ricerca = _modello_di_ricerca(parole)
    filtro = Q()
    for campo in campi:
        righe = righe.alias(**{f"_{campo}": Cast(campo, TextField())})
        for parola in parole:
            filtro |= Q(**{f"_{campo}__icontains": parola})
            # SQLite keeps the JSON with the accents escaped.
            escapata = parola.encode("ascii", "backslashreplace").decode()
            if escapata != parola:
                filtro |= Q(**{f"_{campo}__icontains": escapata})
    cambiate = []
    for riga in righe.filter(filtro).iterator(chunk_size=_LOTTO):
        prima = [getattr(riga, c) for c in campi]
        dopo = [_pulisci(v, ricerca) for v in prima]
        if dopo != prima:
            for campo, valore in zip(campi, dopo, strict=True):
                setattr(riga, campo, valore)
            cambiate.append(riga)
    if cambiate:
        righe.model._base_manager.bulk_update(cambiate, campi, batch_size=_LOTTO)
    return len(cambiate)


def togli_nomi(parole: set[str], email: set[str], *, tranne: tuple = ()) -> None:
    """Names, addresses and numbers of an erased person out of every entry left, of the
    audit log and of the Django admin's own. `email`: their accounts', as the author of
    changes; the entry stays, with neither the address nor where it came from
    [da verificare: the access log keeps the name of who read, this one keeps no name]."""
    from auditlog.models import LogEntry
    from django.contrib.admin.models import LogEntry as VoceAmministrazione
    from django.contrib.contenttypes.models import ContentType

    if email:
        filtro = Q()
        for indirizzo in email:
            filtro |= Q(actor_email__iexact=indirizzo)
        LogEntry.objects.filter(filtro).update(actor_email="", remote_addr=None, remote_port=None)
    esclusi = [ContentType.objects.get_for_model(m).pk for m in tranne]
    togli_parole(
        LogEntry.objects.exclude(content_type_id__in=esclusi).order_by("pk"),
        ("object_repr", "changes", "changes_text", "serialized_data", "additional_data"),
        parole | email,
    )
    togli_parole(
        VoceAmministrazione.objects.order_by("pk"),
        ("object_repr", "change_message"),
        parole | email,
    )
