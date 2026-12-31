from django.contrib import admin

from apps.accounts.amministrazione import SolaLettura
from apps.impostazioni.avvisi_capigruppo import CAMPI_PAGAMENTO

from .models import AnimaleSquadriglia, Gruppo, Incarico, Squadriglia, TipoIncarico, Unita


@admin.register(Gruppo)
class GruppoAdmin(admin.ModelAdmin):
    list_display = ["denominazione", "ordinale", "zona", "regione"]
    # Uploaded in the app only, where the image is checked and re-encoded.
    exclude = ["logo"]
    # Where the families pay: from the app only, which tells the capigruppo.
    readonly_fields = ["contanti_attivo", "carte_attivo", *CAMPI_PAGAMENTO]


@admin.register(Unita)
class UnitaAdmin(admin.ModelAdmin):
    list_display = ["nome", "tipo", "composizione", "codice_unita", "progressivo", "attiva"]
    list_filter = ["tipo", "attiva"]
    # Linking two units makes their staffs one (DEC-279): in the app, by the capigruppo.
    readonly_fields = ["collegata_a"]


@admin.register(Squadriglia)
class SquadrigliaAdmin(admin.ModelAdmin):
    list_display = ["nome", "unita", "sesso", "attiva"]
    list_filter = ["unita", "attiva"]


@admin.register(AnimaleSquadriglia)
class AnimaleSquadrigliaAdmin(admin.ModelAdmin):
    list_display = ["nome", "plurale", "tipo", "attivo"]
    list_filter = ["tipo", "attivo"]


@admin.register(TipoIncarico)
class TipoIncaricoAdmin(admin.ModelAdmin):
    list_display = ["nome", "ambito", "di_servizio", "educativo", "attivo"]


@admin.register(Incarico)
class IncaricoAdmin(SolaLettura, admin.ModelAdmin):
    """Read only (DEC-577): appointed in the app."""

    list_display = [
        "persona",
        "ruolo",
        "gruppo",
        "unita",
        "squadriglia",
        "data_inizio",
        "data_fine",
    ]
    list_filter = ["ruolo"]
