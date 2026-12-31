"""A small invented group for the matrix of the permissions (DEC-596): one person per profile
that matters, and one target per kind of thing a rule is asked about.

Used by `test_matrice_permessi.py`. Everything is dated from today, so the answers never change
with the calendar. A new profile = a line in `_profili`; a new target = a line in `_bersagli`,
under the name of the parameter the rules use for it.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from types import SimpleNamespace

from django.db.models import Model
from django.utils import timezone

from apps.accounts.models import User
from apps.anagrafica.models import (
    Appartenenza,
    AppartenenzaSquadriglia,
    Persona,
    RelazioneTutela,
    UscitaDalGruppo,
)
from apps.babbonatale.models import Partecipante, ScambioRegali
from apps.bacheca.models import Avviso
from apps.buonacaccia.models import EventoBuonaCaccia, TipologiaBuonaCaccia
from apps.cassa.models import Cassa
from apps.cerimonie.models import PartecipazioneVoce, VoceLibro
from apps.documenti.models import Documento
from apps.eventi.models import AltaSquadriglia, Evento, Partecipazione, RiunioneRicorrente
from apps.impostazioni.funzioni import FUNZIONI
from apps.impostazioni.models import Impostazioni
from apps.iscrizioni.models import RichiestaIscrizione
from apps.note.models import Nota
from apps.organizzazione.models import (
    BozzaSquadriglie,
    Gruppo,
    Incarico,
    Squadriglia,
    SquadrigliaInBozza,
    Unita,
)
from apps.progressione.models import Impresa
from apps.quote.models import (
    Pagamento,
    Quota,
    RipartizionePagamento,
    SegnalazionePagamento,
    TipoQuota,
)
from apps.tribu.models import Totem
from apps.verbali.models import Verbale, VerbaleCollegato

from .conftest import crea_persona, nato_anni_fa

OGGI = date.today()
DA_TEMPO = OGGI - timedelta(days=400)


@dataclass
class Mondo:
    # Profile → the account asking.
    profili: dict[str, User] = field(default_factory=dict)
    # Name of a parameter → the targets, each with a name for the file.
    bersagli: dict[str, dict[str, object]] = field(default_factory=dict)
    # (model, pk) → the same names, to read the rules that answer with a list.
    nomi: dict[tuple, str] = field(default_factory=dict)

    def chiama(self, nome: str, oggetto: Model) -> Model:
        self.nomi[(type(oggetto), oggetto.pk)] = nome
        return oggetto

    def nome_di(self, oggetto: Model) -> str:
        return self.nomi[(type(oggetto), oggetto.pk)]


def crea_mondo() -> Mondo:
    m = Mondo()
    imp = Impostazioni.carica()
    imp.funzioni_attive = sorted(FUNZIONI)
    imp.save()
    gruppo = Gruppo.objects.create(denominazione="Prova 1", ordinale="T9999")
    u = _unita(m, gruppo)
    sq = m.chiama(
        "aquile", Squadriglia.objects.create(unita=u["reparto"], nome="Aquile", sesso="F")
    )
    altra_sq = m.chiama(
        "lupi", Squadriglia.objects.create(unita=u["reparto"], nome="Lupi", sesso="M")
    )
    p = _profili(m, gruppo, u, sq)
    _bersagli(m, p, u, sq, altra_sq)
    return m


def _unita(m: Mondo, gruppo) -> dict[str, Unita]:
    # Two L/C units linked to each other: their staffs count as one (DEC-279).
    tipi = {
        "coca": "COMUNITA_CAPI",
        "reparto": "REPARTO",
        "clan": "CLAN_FUOCO",
        "branco": "BRANCO",
        "cerchio_collegato": "CERCHIO",
    }
    u = {
        nome: m.chiama(
            nome, Unita.objects.create(gruppo=gruppo, nome=nome, tipo=tipo, composizione="X")
        )
        for nome, tipo in tipi.items()
    }
    u["branco"].collegata_a = u["cerchio_collegato"]
    u["cerchio_collegato"].collegata_a = u["branco"]
    u["branco"].save()
    u["cerchio_collegato"].save()
    return u


def _profili(m: Mondo, gruppo, u, sq) -> dict[str, Persona]:
    p: dict[str, Persona] = {}

    def persona(nome, unita=None, ruolo="RAGAZZO", *, anni=35, account=True, fine=None, **campi):
        login = f"{nome}@example.invalid" if account else None
        x = crea_persona(nome, "Prova", login, data_nascita=nato_anni_fa(anni), **campi)
        if unita:
            Appartenenza.objects.create(
                persona=x, unita=unita, ruolo=ruolo, data_inizio=DA_TEMPO, data_fine=fine
            )
        p[nome] = m.chiama(nome, x)
        if account:
            m.profili[nome] = x.utente
        return x

    def incarico(nome, ruolo, **dove):
        # `create`, not `full_clean`: a role left open after its membership is on purpose.
        x = Incarico.objects.create(persona=p[nome], ruolo=ruolo, data_inizio=DA_TEMPO, **dove)
        m.chiama(f"incarico {ruolo}", x)

    coca, reparto = u["coca"], u["reparto"]
    for nome, ruolo, dove in (
        ("capogruppo", "CAPOGRUPPO", {"gruppo": gruppo}),
        ("ae_gruppo", "AE_GRUPPO", {"gruppo": gruppo}),
        ("capo_unita", "CAPO_UNITA", {"unita": reparto}),
        ("staff", "STAFF", {"unita": reparto}),
        ("staff_altra_unita", "STAFF", {"unita": u["branco"]}),
        ("staff_clan", "STAFF", {"unita": u["clan"]}),
        ("capo_senza_servizio", None, {}),
        ("tesoriere_gruppo", "TESORIERE_GRUPPO", {"gruppo": gruppo}),
        ("delegato_censimenti", "DELEGATO_CENSIMENTI", {"gruppo": gruppo}),
        ("amministratore_capo", "AMMINISTRATORE", {"gruppo": gruppo}),
    ):
        persona(nome, coca, "CAPO")
        if ruolo:
            incarico(nome, ruolo, **dove)
    # A role given while still waiting for BuonaStrada, and one left open by who left.
    persona("capo_in_attesa", coca, "CAPO", codice_socio="9000000001")
    incarico("capo_in_attesa", "CAPO_UNITA", unita=reparto)
    persona("ex_capo", coca, "CAPO", fine=OGGI - timedelta(days=30))
    incarico("ex_capo", "CAPO_UNITA", unita=reparto)
    # Not a capo, not in the registry: only the account made on the command line.
    m.profili["amministratore"] = User.objects.create_user(
        email="amministratore@example.invalid", amministratore_tecnico=True
    )

    persona("tesoriere_rs", u["clan"], anni=20)
    incarico("tesoriere_rs", "TESORIERE_UNITA", unita=u["clan"])
    persona("rs_maggiorenne", u["clan"], anni=19)
    for nome in ("csq", "vcsq", "ragazzo"):
        persona(nome, reparto, anni=14)
    persona("squadrigliere_senza_account", reparto, anni=14, account=False)
    for nome in ("csq", "vcsq", "ragazzo", "squadrigliere_senza_account"):
        AppartenenzaSquadriglia.objects.create(
            persona=p[nome], squadriglia=sq, data_inizio=DA_TEMPO
        )
    incarico("csq", "CSQ", squadriglia=sq)
    incarico("vcsq", "VCSQ", squadriglia=sq)
    persona(
        "ragazzo_altra_unita", u["branco"], anni=9, account=False, autoiscrizione_il=timezone.now()
    )
    persona("genitore")
    persona("genitore_di_maggiorenne")
    for tutore, figlio in (("genitore", "ragazzo"), ("genitore_di_maggiorenne", "rs_maggiorenne")):
        RelazioneTutela.objects.create(tutore=p[tutore], minore=p[figlio], tipo="GENITORE")
    persona("ex_socio", u["clan"], anni=22, fine=OGGI - timedelta(days=30))
    persona("estraneo")
    for nome in ("capo_senza_servizio", "rs_maggiorenne"):
        Totem.objects.create(persona=p[nome], nome="Totem")
    return p


def _evento(m, nome, livello, tipo, *, fra=2, giorni=0, unita=(), invitati=(), **campi) -> Evento:
    inizio = timezone.now() + timedelta(days=fra)
    e = Evento.objects.create(
        titolo=nome,
        livello=livello,
        tipo=tipo,
        inizio=inizio,
        fine=inizio + timedelta(days=giorni),
        **campi,
    )
    e.unita.set(unita)
    for x in invitati:
        Partecipazione.objects.create(evento=e, persona=x)
    return m.chiama(nome, e)


def _eventi(m: Mondo, p, u, sq) -> dict[str, Evento]:
    reparto = [u["reparto"]]
    squadra = [p["csq"], p["vcsq"], p["ragazzo"]]
    riunione = {"tipo": "RIUNIONE", "livello": "UNITA"}
    e = [
        # Two days from now: the days in which who manages it reads the capi's medical forms.
        _evento(
            m,
            "uscita_reparto",
            "UNITA",
            "USCITA",
            giorni=1,
            unita=reparto,
            invitati=[*squadra, p["staff_altra_unita"]],
        ),
        _evento(m, "evento_di_gruppo", "GRUPPO", "ALTRO", invitati=[*squadra, p["rs_maggiorenne"]]),
        _evento(
            m, "missione_squadriglia", "SQUADRIGLIA", "MISSIONE", squadriglia=sq, invitati=squadra
        ),
        _evento(
            m, "riunione_squadriglia", "SQUADRIGLIA", "RIUNIONE", squadriglia=sq, invitati=squadra
        ),
        _evento(
            m, "consiglio_capi", **riunione, cerchia="CONCA", unita=reparto, invitati=[p["csq"]]
        ),
        _evento(
            m,
            "riunione_staff",
            **riunione,
            cerchia="STAFF",
            unita=reparto,
            invitati=[p["staff"], p["capo_senza_servizio"], p["ex_capo"]],
        ),
        _evento(
            m,
            "riunione_scelti",
            **riunione,
            cerchia="SCELTI",
            creato_da=p["ex_capo"].utente,
            invitati=[p["ragazzo"], p["capo_senza_servizio"], p["ex_socio"]],
        ),
        _evento(
            m,
            "riunione_coca",
            **riunione,
            unita=[u["coca"]],
            invitati=[p["capo_senza_servizio"], p["capo_in_attesa"], p["ex_capo"]],
        ),
        _evento(
            m,
            "riunione_genitori",
            **riunione,
            cerchia="GENITORI",
            unita=reparto,
            invitati=[p["genitore"]],
        ),
        _evento(
            m,
            "assemblea",
            "GRUPPO",
            "RIUNIONE",
            cerchia="SOCI",
            invitati=[p["genitore"], p["rs_maggiorenne"], p["ex_socio"]],
        ),
        _evento(
            m,
            "buonacaccia_di_un_rs",
            "ESTERNO",
            "CAMPO",
            creato_da=p["rs_maggiorenne"].utente,
            invitati=[p["rs_maggiorenne"]],
        ),
        _evento(
            m,
            "buonacaccia_di_un_minore",
            "ESTERNO",
            "CAMPO",
            creato_da=p["ex_capo"].utente,
            invitati=[p["ragazzo"]],
        ),
    ]
    tipologia = TipologiaBuonaCaccia.objects.order_by("pk").first()
    # Confirmed by themself: from then on who manages the outing reads their medical form.
    e[0].conferme_capi.create(persona=p["staff_altra_unita"])
    for x in e[-2:]:
        EventoBuonaCaccia.objects.create(evento=x, tipologia=tipologia)
    return {x.titolo: x for x in e}


def _verbali(m: Mondo, p, eventi) -> tuple[dict, dict]:
    """Definitive minutes in the database, their drafts only in memory: the rules look at the
    state, and a meeting has one set of minutes."""
    redattori = {"riunione_squadriglia": p["vcsq"], "riunione_staff": p["ex_capo"]}
    verbali = {}
    for nome in (
        "riunione_squadriglia",
        "consiglio_capi",
        "riunione_staff",
        "riunione_scelti",
        "riunione_coca",
        "riunione_genitori",
        "assemblea",
    ):
        campi = {"evento": eventi[nome], "redattore": redattori.get(nome)}
        verbali[f"{nome} in bozza"] = Verbale(**campi, stato="BOZZA")
        verbali[f"{nome} definitivo"] = Verbale.objects.create(**campi, stato="DEFINITIVO")
    collegati = {
        f"riunione_coca {stato.lower()}": VerbaleCollegato(
            evento=eventi["riunione_coca"], tipo="CAPI_GRUPPO", stato=stato
        )
        for stato in ("BOZZA", "DEFINITIVO")
    }
    return verbali, collegati


def _soldi(m: Mondo, p, u) -> None:
    tipo = TipoQuota.objects.create(
        nome="Quota", categoria="GRUPPO", anno=OGGI.year, importo=10, destinatari="TUTTI"
    )

    def pagamento(numero, persona, da):
        x = Pagamento.objects.create(
            data=OGGI,
            importo=1,
            metodo="CONTANTI",
            versato_da="Prova",
            anno_ricevuta=OGGI.year,
            numero_ricevuta=numero,
            registrato_da=da.utente,
        )
        if persona is not None:
            quota = quote[persona.pk]
            RipartizionePagamento.objects.create(pagamento=x, quota=quota, importo=1)
        return x

    quote = {
        x.pk: Quota.objects.create(
            tipo=tipo, persona=x, periodo=OGGI, scadenza=OGGI + timedelta(days=30), importo=10
        )
        for x in (p["ragazzo"], p["rs_maggiorenne"])
    }
    m.bersagli["pagamento"] = {
        "del ragazzo, registrato dallo staff": pagamento(1, p["ragazzo"], p["staff"]),
        "del ragazzo, registrato da ex_capo": pagamento(2, p["ragazzo"], p["ex_capo"]),
        "di rs_maggiorenne": pagamento(3, p["rs_maggiorenne"], p["tesoriere_rs"]),
    }
    segnalazione = SegnalazionePagamento.objects.create(
        metodo="BONIFICO", importo=1, data=OGGI, segnalata_da=p["genitore"].utente
    )
    segnalazione.quote.add(quote[p["ragazzo"].pk])
    m.bersagli["segnalazione"] = {"del genitore": segnalazione}
    m.bersagli["cassa"] = {
        nome: Cassa.objects.create(nome=nome, tipo=tipo, unita=unita, data_saldo_iniziale=DA_TEMPO)
        for nome, tipo, unita in (
            ("conto del gruppo", "BANCA", None),
            ("contanti del gruppo", "CONTANTI", None),
            ("cassa del reparto", "CONTANTI", u["reparto"]),
            ("cassa del clan", "CONTANTI", u["clan"]),
        )
    }


def _scritti(m: Mondo, p, u, sq) -> None:
    """What someone wrote: the author, and who left after writing."""

    def nota(autore, tipo="STAFF", **chi):
        return Nota.objects.create(
            persona=p["ragazzo"], tipo=tipo, testo="Prova", autore=p[autore].utente, **chi
        )

    tutti = {"visibile_ragazzo": True, "visibile_genitori": True, "visibile_csq": True}
    m.bersagli["nota"] = {
        "dello staff, riservata": nota("staff"),
        "dello staff, per tutti": nota("staff", **tutti),
        "di ex_capo": nota("ex_capo"),
        "del csq": nota("csq", tipo="CSQ"),
    }
    m.bersagli["avviso"] = {
        nome: Avviso.objects.create(
            titolo=nome,
            destinatari=per,
            unita=unita,
            autore=p[autore].utente,
            scade_il=OGGI + timedelta(days=giorni),
            pubblicato_il=timezone.now() if uscito else None,
        )
        for nome, per, unita, autore, giorni, uscito in (
            ("alle famiglie del reparto", "FAMIGLIE", u["reparto"], "staff", 9, True),
            ("ai capi", "CAPI", None, "capo_senza_servizio", 9, True),
            ("a tutti, di ex_capo", "TUTTI", None, "ex_capo", 9, True),
            ("a tutti, bozza", "TUTTI", None, "staff", 9, False),
            ("a tutti, scaduto", "TUTTI", None, "staff", -9, True),
        )
    }
    m.bersagli["documento"] = {}
    for nome, autore, campi in (
        ("per la Co.Ca.", "capo_senza_servizio", {"per_coca": True}),
        ("per i genitori, di ex_capo", "ex_capo", {"per_genitori": True}),
        ("per i ragazzi del reparto", "staff", {"unita_ragazzi": True}),
    ):
        d = Documento.objects.create(
            titolo=nome, nome_file="x.pdf", dimensione=1, autore=p[autore].utente, **campi
        )
        if "unita_ragazzi" in campi:
            d.unita.add(u["reparto"])
        m.bersagli["documento"][nome] = d

    voci = {
        "del gruppo, con il ragazzo aggiunto": VoceLibro.objects.create(titolo="1"),
        "del reparto, vissuta da rs_maggiorenne": VoceLibro.objects.create(
            titolo="2", ambito="UNITA"
        ),
        "della squadriglia": VoceLibro.objects.create(titolo="3", ambito="SQUADRIGLIE"),
    }
    gruppo_, reparto_, squadriglia_ = voci.values()
    gruppo_.aggiunti.add(p["ragazzo"])
    reparto_.unita.add(u["reparto"])
    PartecipazioneVoce.objects.create(voce=reparto_, persona=p["rs_maggiorenne"], data=OGGI)
    squadriglia_.squadriglie.add(sq)
    m.bersagli["voce"] = voci
    m.bersagli["impresa"] = {
        "del reparto, con il ragazzo nel consiglio": Impresa.objects.create(
            reparto=u["reparto"], livello="REPARTO", titolo="1", dal=OGGI
        ),
        "della squadriglia": Impresa.objects.create(
            reparto=u["reparto"], livello="SQUADRIGLIA", squadriglia=sq, titolo="2", dal=OGGI
        ),
    }
    m.bersagli["impresa"]["del reparto, con il ragazzo nel consiglio"].consiglio.add(p["ragazzo"])
    m.bersagli["scambio"] = {
        nome: ScambioRegali.objects.create(
            nome=nome,
            unita=unita,
            squadriglia=squadriglia,
            consegna_il=OGGI,
            estratto_il=timezone.now(),
        )
        for nome, unita, squadriglia in (
            ("del gruppo", None, None),
            ("del reparto", u["reparto"], None),
            ("della squadriglia", u["reparto"], sq),
        )
    }
    regalo = Partecipante.objects.create(
        scambio=m.bersagli["scambio"]["del reparto"], persona=p["ragazzo"], a_chi=p["csq"]
    )
    m.chiama("il regalo del ragazzo", regalo)


def _bersagli(m: Mondo, p, u, sq, altra_sq) -> None:
    eventi = _eventi(m, p, u, sq)
    verbali, collegati = _verbali(m, p, eventi)
    _soldi(m, p, u)
    _scritti(m, p, u, sq)

    persone = {
        nome: p[nome]
        for nome in (
            "ragazzo",
            "squadrigliere_senza_account",
            "ragazzo_altra_unita",
            "rs_maggiorenne",
            "capo_senza_servizio",
            "capo_in_attesa",
            "genitore",
            "ex_socio",
        )
    }
    # A capo invited to the reparto's outing of these days.
    persone["staff_altra_unita"] = p["staff_altra_unita"]
    unita_e_nessuna = {
        "tutto il gruppo": None,
        **{n: x.pk for n, x in u.items() if n != "cerchio_collegato"},
    }
    serie = {
        cerchia: RiunioneRicorrente.objects.create(
            titolo=cerchia,
            cerchia=cerchia,
            unita=u["reparto"],
            giorno_settimana=5,
            ora_inizio="17:00",
            ora_fine="19:00",
            dal=OGGI,
            al=OGGI,
        )
        for cerchia in ("TUTTI", "STAFF")
    }
    eventi["riunione_staff"].riunione = serie["STAFF"]
    eventi["riunione_staff"].save()
    bozza = BozzaSquadriglie.objects.create(
        unita=u["reparto"], data_inizio=OGGI, visibile_ai_capi_squadriglia=True
    )
    SquadrigliaInBozza.objects.create(bozza=bozza, unita=u["reparto"], sesso="F", capo=p["csq"])
    provvisoria = m.chiama(
        "provvisoria",
        Squadriglia.objects.create(unita=u["reparto"], nome="Nuova", sesso="F", provvisoria=True),
    )
    m.chiama("alta_squadriglia", AltaSquadriglia.objects.create(reparto=u["reparto"], nome="Alta"))

    def richiesta(stato, persona, **campi):
        return RichiestaIscrizione.objects.create(
            unita=u["reparto"],
            nome="Nuovo",
            cognome="Prova",
            data_nascita=nato_anni_fa(12),
            codice_fiscale="",
            stato=stato,
            persona=persona,
            utente=p["estraneo"].utente,
            **campi,
        )

    uscito = Appartenenza.objects.get(persona=p["ex_socio"])
    ex_capo = Appartenenza.objects.get(persona=p["ex_capo"])

    def uscita(persona, appartenenza):
        chiusi = [{"modello": "appartenenza", "pk": appartenenza.pk}]
        return UscitaDalGruppo.objects.create(
            persona=persona, data=OGGI, chiusure={"chiusi": chiusi}
        )

    m.bersagli |= {
        "persona": persone,
        "genitore": {"genitore": p["genitore"]},
        "figlio": {"ragazzo": p["ragazzo"]},
        "capo": {n: p[n] for n in ("capo_senza_servizio", "ex_capo")},
        "bersaglio": {
            n: m.profili[n]
            for n in (
                "ragazzo",
                "genitore",
                "rs_maggiorenne",
                "staff",
                "capogruppo",
                "amministratore",
            )
        },
        "unita": dict(u),
        "reparto": {"reparto": u["reparto"]},
        "unita_id": unita_e_nessuna,
        "squadriglia": {"aquile": sq, "lupi": altra_sq, "provvisoria": provvisoria},
        "evento": eventi,
        "verbale": verbali,
        "collegato": collegati,
        "serie": serie,
        "bozza": {"aperta, mostrata al csq": bozza},
        "uscita": {
            "di un ragazzo del clan": uscita(p["ex_socio"], uscito),
            "di un capo": uscita(p["ex_capo"], ex_capo),
        },
        "richiesta": {
            "da accogliere, chiesta da estraneo": richiesta("IN_ATTESA", None),
            "completata, chiesta da estraneo": richiesta("COMPLETATA", p["ragazzo"]),
        },
        "categoria": {c: c for c in ("contatti", "sanitarie", "scheda", "quote")},
        "creatore_id": {n: m.profili[n].pk for n in ("staff", "ex_capo")},
    }
    for parametro in ("nota", "avviso", "documento", "voce", "impresa", "bozza"):
        for nome, x in m.bersagli[parametro].items():
            m.chiama(nome, x)


def richiesta_web(utente) -> SimpleNamespace:
    """What the rules that take the request read of it."""
    return SimpleNamespace(auth=utente, impersonatore=None)
