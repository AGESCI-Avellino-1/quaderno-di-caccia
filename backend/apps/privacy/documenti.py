"""The documents waiting for a check (DEC-516): the signed privacy forms (DEC-447) and the
scans of the medical form (DEC-290) this user may check, the oldest first, so that they are
checked one after the other without opening each member's page. Names and kinds only: the
files are read through their own endpoints, which keep the access log (DEC-101)."""

from apps.permessi import policy

from .censimento import membri
from .models import PrivacyFirmata, StatoFirmata


def da_verificare(user) -> list[dict]:
    from apps.sanitaria.models import AllegatoSanitario, InformazioniSanitarie

    if policy.e_capo_in_attesa(user):
        return []
    unita = {p.pk: u for p, u, _ in membri()}
    documenti = []
    # The newest form of each member only: an older one waiting was replaced.
    ultime: set[int] = set()
    privacy: dict[int, bool] = {}
    for f in PrivacyFirmata.objects.select_related("persona").order_by("persona_id", "-creato_il"):
        if f.persona_id in ultime:
            continue
        ultime.add(f.persona_id)
        if f.stato != StatoFirmata.DA_VERIFICARE:
            continue
        if f.persona_id not in privacy:
            privacy[f.persona_id] = policy.puo_gestire_privacy(user, f.persona)
        if privacy[f.persona_id]:
            documenti.append(
                _voce("PRIVACY", f, f"Privacy firmata ({f.get_tipo_display().lower()})", unita)
                | {"tipo": f.tipo, "nome_file": f"privacy-{f.pk}.pdf"}
                | {"tipo_contenuto": "application/pdf"}
            )
    sanitarie: dict[int, bool] = {}
    # The signed form is confirmed on the medical form in the app: without one, a capo
    # transcribes the paper first (DEC-517).
    con_scheda = set(InformazioniSanitarie.objects.values_list("persona_id", flat=True))
    for a in (
        AllegatoSanitario.objects.filter(verificato_il__isnull=True)
        .exclude(file="")
        .select_related("persona")
    ):
        if a.persona_id not in sanitarie:
            sanitarie[a.persona_id] = policy.puo_registrare_firma_sanitaria(user, a.persona)
        if sanitarie[a.persona_id]:
            documenti.append(
                _voce("SANITARIO", a, a.get_tipo_display(), unita)
                | {"tipo": a.tipo, "nome_file": a.nome_file, "tipo_contenuto": a.tipo_contenuto}
                | {
                    "scheda_compilata": a.persona_id in con_scheda,
                    "puo_trascrivere": policy.puo_modificare_sanitarie(user, a.persona),
                }
            )
    return sorted(documenti, key=lambda d: (d["caricato_il"], d["genere"], d["id"]))


def conta(user) -> int:
    return len(da_verificare(user))


def _voce(genere: str, oggetto, documento: str, unita: dict[int, str]) -> dict:
    p = oggetto.persona
    return {
        "genere": genere,
        "id": oggetto.pk,
        "persona_id": p.pk,
        "nome": p.nome,
        "cognome": p.cognome,
        "unita": unita.get(p.pk, ""),
        "documento": documento,
        "caricato_il": oggetto.creato_il,
    }
