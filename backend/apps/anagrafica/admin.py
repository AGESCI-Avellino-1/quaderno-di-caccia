from django.contrib import admin

from apps.accounts.amministrazione import SolaLettura

from .models import (
    Appartenenza,
    AppartenenzaSquadriglia,
    CorrezioneAnagrafica,
    Persona,
    RelazioneTutela,
)


class AppartenenzaInline(SolaLettura, admin.TabularInline):
    model = Appartenenza
    extra = 0


class TutoriInline(SolaLettura, admin.TabularInline):
    """Read only as well: a parent reads the whole file of the child (DEC-16).
    [da verificare]: the decision names roles, memberships and accounts (DEC-577)."""

    model = RelazioneTutela
    fk_name = "minore"
    extra = 0


@admin.register(Persona)
class PersonaAdmin(admin.ModelAdmin):
    list_display = ["cognome", "nome", "codice_socio", "stato_socio", "utente"]
    search_fields = ["cognome", "nome", "codice_socio", "codice_fiscale"]
    list_filter = ["stato_socio"]
    # Whose the account is, and what lets a capo or a ragazzo in (DEC-400, DEC-443,
    # DEC-519), change only in the app (DEC-577).
    readonly_fields = [
        "utente",
        "codice_socio",
        "abilitato_come_censito_il",
        "abilitato_come_censito_da",
        "codice_socio_a_mano_il",
        "codice_socio_a_mano_da",
        "autoiscrizione_il",
        "autoiscrizione_da",
    ]
    inlines = [AppartenenzaInline, TutoriInline]


@admin.register(AppartenenzaSquadriglia)
class AppartenenzaSquadrigliaAdmin(SolaLettura, admin.ModelAdmin):
    list_display = ["persona", "squadriglia", "data_inizio", "data_fine"]


@admin.register(CorrezioneAnagrafica)
class CorrezioneAnagraficaAdmin(admin.ModelAdmin):
    list_display = [
        "persona",
        "campo",
        "valore_precedente",
        "valore_corretto",
        "stato",
        "creato_il",
    ]
    list_filter = ["stato", "campo"]
    raw_id_fields = ["persona"]
