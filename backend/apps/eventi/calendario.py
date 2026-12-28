"""The personal calendar feed (DEC-79), RFC 5545 written by hand: title, dates and place
of the user's and their children's events, nothing else (no names, no notes); the link of a
meeting online (DEC-402); the agenda of the parents' meetings and of the assembly, which
their convocation already emails, and for the Co.Ca. and the staffs only the link to the
meeting in the app: their agenda never leaves it (DEC-412)."""

from datetime import UTC, datetime, timedelta

from django.conf import settings
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.buonacaccia.archivio import senza_archiviati
from apps.organizzazione.models import Branca, TipoUnita
from apps.permessi import policy

from .models import Cerchia, Evento, Livello, Modalita, StatoPartecipazione

# A capo chooses among these views, the first by default (DEC-143, DEC-334); everyone else
# has one. A feed without a view keeps giving "unita": links people already subscribed to.
VISTE = {
    "miei": "Tutti i miei eventi",
    "unita": "Solo la mia unità",
    "coca": "Co.Ca. e la mia unità",
    "gruppo": "Tutto il gruppo",
}


def eventi_del_calendario(
    utente, vista: str = "unita", archiviati: bool = False
) -> QuerySet[Evento]:
    """The events of the view; the archived ones, where nobody goes, only when asked
    (DEC-567)."""
    eventi = _eventi_della_vista(utente, vista)
    return eventi if archiviati else senza_archiviati(eventi)


def _eventi_della_vista(utente, vista: str) -> QuerySet[Evento]:
    """Always the events the user's children take part in. Anyone else: the events
    they take part in. A capo, by view: the events of the units they serve; also
    those of the Co.Ca. and of the whole group; or every event of the group (their own
    participation as a member of the Co.Ca. is the second view, not the first; their own
    BuonaCaccia events are in every view). "miei": what they are invited to, the units
    they serve and the Co.Ca., but no group event without an invitation (DEC-334)."""
    persone = [p.pk for p in policy.tutelati(utente) if policy.genitori_vedono(p, "scheda")]
    propria = policy.persona_di(utente)
    capo = propria is not None and policy.e_capo(utente)
    if propria is not None and (not capo or vista == "miei"):
        persone.append(propria.pk)
    filtro = Q(
        partecipazioni__persona_id__in=persone,
        partecipazioni__stato=StatoPartecipazione.INVITATO,
    )
    if capo:
        if vista == "gruppo":
            # Not the staff meetings of others (DEC-401).
            return policy.eventi_visibili(utente).order_by("inizio")
        # Their own BuonaCaccia events (a training camp, DEC-164) in every view.
        filtro |= Q(
            livello=Livello.ESTERNO,
            partecipazioni__persona=propria,
            partecipazioni__stato=StatoPartecipazione.INVITATO,
        )
        # With the unit's assistente ecclesiastico and the linked units (DEC-279, DEC-281).
        servite = policy._unita_servite(utente)
        filtro |= Q(unita__in=servite) | Q(squadriglia__unita__in=servite)
        if vista == "miei":
            filtro |= Q(unita__tipo=TipoUnita.COMUNITA_CAPI) | Q(
                livello=Livello.BRANCA, branca=Branca.COCA
            )
        if vista == "coca":
            filtro |= (
                Q(livello=Livello.GRUPPO)
                | Q(unita__tipo=TipoUnita.COMUNITA_CAPI)
                | Q(livello=Livello.BRANCA, branca=Branca.COCA)
            )
    eventi = Evento.objects.filter(filtro).distinct().order_by("inizio")
    # People chosen one by one: not for the parents of an adult (DEC-430).
    riservate = policy.eventi_visibili(utente).filter(cerchia=Cerchia.SCELTI)
    return eventi.exclude(Q(cerchia=Cerchia.SCELTI) & ~Q(pk__in=riservate.values("pk")))


def _testo(valore: str) -> str:
    return (
        valore.replace("\\", "\\\\")
        .replace(";", r"\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def _piega(riga: str) -> str:
    """Lines longer than 75 octets are folded (RFC 5545, 3.1)."""
    dati = riga.encode("utf-8")
    if len(dati) <= 75:
        return riga
    parti, inizio = [], 0
    while inizio < len(dati):
        fine = min(inizio + (75 if not parti else 74), len(dati))
        while fine < len(dati) and (dati[fine] & 0xC0) == 0x80:  # not inside a character
            fine -= 1
        parti.append(dati[inizio:fine].decode("utf-8"))
        inizio = fine
    return "\r\n ".join(parti)


def _utc(momento: datetime) -> str:
    return momento.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def _estremi(evento) -> list[str]:
    """With no start time, an event of whole days: its end in the file is the day after
    (RFC 5545) (DEC-391)."""
    if evento.senza_ora_inizio:
        dal = timezone.localdate(evento.inizio)
        al = timezone.localdate(evento.fine) + timedelta(days=1)
        return [f"DTSTART;VALUE=DATE:{dal:%Y%m%d}", f"DTEND;VALUE=DATE:{al:%Y%m%d}"]
    return [f"DTSTART:{_utc(evento.inizio)}", f"DTEND:{_utc(evento.fine)}"]


def _descrizione(evento) -> str:
    from apps.verbali.convocazione import testo_ordine_del_giorno
    from apps.verbali.models import TipoVerbale
    from apps.verbali.servizi import tipo_di

    parti = []
    if evento.modalita != Modalita.PRESENZA and evento.link:
        parti.append(f"Link della riunione: {evento.link}")
    tipo = tipo_di(evento)
    if tipo in (TipoVerbale.GENITORI, TipoVerbale.ASSEMBLEA):
        parti.append(testo_ordine_del_giorno(evento))
    elif (
        tipo in (TipoVerbale.COCA, TipoVerbale.STAFF, TipoVerbale.SCELTI)
        and evento.ordine_del_giorno.strip()
    ):
        parti.append(f"Ordine del giorno nell'app: {settings.FRONTEND_URL}/riunioni/{evento.pk}")
    return "\n\n".join(p for p in parti if p)


def ics(eventi) -> str:
    dominio = settings.FRONTEND_URL.split("//", 1)[-1].split("/", 1)[0]
    righe = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Quaderno di Caccia//QdC//IT",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Quaderno di Caccia",
    ]
    adesso = _utc(datetime.now(UTC))
    for evento in eventi:
        righe += [
            "BEGIN:VEVENT",
            f"UID:evento-{evento.pk}@{dominio}",
            f"DTSTAMP:{adesso}",
            f"LAST-MODIFIED:{_utc(evento.aggiornato_il)}",
            *_estremi(evento),
            f"SUMMARY:{_testo(evento.titolo)}",
        ]
        if evento.modalita == Modalita.ONLINE:
            righe.append(f"LOCATION:{_testo(evento.link)}")
        elif evento.luogo:
            righe.append(f"LOCATION:{_testo(evento.luogo)}")
        descrizione = _descrizione(evento)
        if descrizione:
            righe.append(f"DESCRIPTION:{_testo(descrizione)}")
        righe.append(f"URL:{settings.FRONTEND_URL}/eventi/{evento.pk}")
        righe.append("STATUS:CANCELLED" if evento.annullato_il else "STATUS:CONFIRMED")
        righe.append("END:VEVENT")
    righe.append("END:VCALENDAR")
    return "\r\n".join(_piega(r) for r in righe) + "\r\n"
