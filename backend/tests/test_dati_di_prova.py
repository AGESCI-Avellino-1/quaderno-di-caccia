"""The invented people behind the manual's screenshots (DEC-235)."""

import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings

from apps.accounts.models import Invito, User
from apps.anagrafica.models import Persona
from apps.attesa.models import InAttesa
from apps.bacheca.models import Avviso
from apps.buonacaccia.models import DaIscrivere, IscrizioneBuonaCaccia
from apps.eventi.models import Evento
from apps.iscrizioni.models import CodiceIscrizione, RichiestaIscrizione
from apps.note.models import Nota, RegoleRapporto, TipoNota
from apps.organizzazione.models import Incarico, RuoloIncarico
from apps.permessi import policy
from apps.progressione.models import CartaClan, Stagione
from apps.quote.models import Pagamento
from apps.verbali.models import Verbale


@pytest.mark.django_db
def test_refused_without_debug():
    with pytest.raises(CommandError, match="Solo in sviluppo"):
        call_command("dati_di_prova")
    assert not Persona.objects.exists()


@pytest.mark.django_db(transaction=True)
@override_settings(DEBUG=True)
def test_every_profile_can_log_in(tmp_path):
    call_command("dati_di_prova", verbosity=0)

    assert User.objects.count() == 12
    for utente in User.objects.all():
        assert utente.check_password("manuale-di-prova")
        assert utente.emailaddress_set.get().verified
    mario = Persona.objects.get(nome="Mario", cognome="Rossi")
    assert {f.nome for f in policy.tutelati(mario.utente)} == {"Giulia", "Luca"}
    assert Incarico.objects.get(ruolo=RuoloIncarico.CAPOGRUPPO).persona.nome == "Laura"
    assert Incarico.objects.filter(ruolo=RuoloIncarico.CSQ).count() == 2
    assert Invito.objects.get(token="invito-di-prova").persona.nome == "Anna Maria"
    # The group's activity, created through the API.
    giulia = Persona.objects.get(nome="Giulia", cognome="Rossi")
    assert giulia.informazioni_sanitarie.allergie.count() == 2
    # The reparto's weekly meetings (16 Saturdays), one of the Co.Ca. with its minutes, one
    # of the parents, the assembly, an outing, a group party and two BuonaCaccia camps, one
    # with two people still to be registered.
    assert Evento.objects.filter(tipo="RIUNIONE").count() == 19
    assert Verbale.objects.filter(stato="DEFINITIVO").count() == 1
    assert Evento.objects.exclude(tipo="RIUNIONE").count() == 4
    assert {(v.persona.nome, v.capo_unita.nome, v.esito) for v in DaIscrivere.objects.all()} == {
        ("Alice", "Marco", ""),
        ("Matteo", "Marco", ""),
    }
    iscrizione = IscrizioneBuonaCaccia.objects.get()
    assert iscrizione.partecipazione.persona == giulia
    assert iscrizione.liberatoria_da_firmare
    assert Pagamento.objects.count() == 1
    assert Avviso.objects.count() == 3
    assert CodiceIscrizione.objects.get().codice == "CERCHIO2027"
    assert InAttesa.objects.get(token="attesa-di-prova").nome == "Pietro"
    # The strada of the scolta and the sentiero of the coccinella (manual, ragazzo part).
    chiara = Persona.objects.get(nome="Chiara", cognome="Russo")
    assert chiara.periodi_branca.get().punti_strada.count() == 1
    assert CartaClan.objects.exclude(in_vigore_dal=None).count() == 1
    assert Stagione.objects.get().unita.nome == "Fiordaliso"
    # The capi's part: a request to accept, rules on the relationship with a minor.
    assert RichiestaIscrizione.objects.get().nome == "Marta"
    assert RegoleRapporto.objects.get().persona.nome == "Luca"
    assert Nota.objects.filter(tipo=TipoNota.STAFF).count() == 1

    with pytest.raises(CommandError, match="--azzera"):
        call_command("dati_di_prova", verbosity=0)
    # The invented export, saved for the import preview in the manual.
    export = tmp_path / "export.csv"
    call_command("dati_di_prova", "--azzera", "--csv", str(export), verbosity=0)
    assert b"CODICE SOCIO" in export.read_bytes()
    assert User.objects.count() == 12
