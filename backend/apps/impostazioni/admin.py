from django.contrib import admin

from .models import Impostazioni


@admin.register(Impostazioni)
class ImpostazioniAdmin(admin.ModelAdmin):
    list_display = ["nome_sito", "nome_gruppo", "aggiornato_il"]
    # The secrets never, and where they are sent only from the app, which asks for the secret
    # again when the address changes and tells the capigruppo.
    exclude = ["smtp_password", "gmail_client_secret", "gmail_refresh_token", "ia_chiave"]
    readonly_fields = [
        "email_di_prova",
        "modo_invio",
        "mittente",
        "smtp_host",
        "smtp_porta",
        "smtp_sicurezza",
        "smtp_utente",
        "gmail_client_id",
        "gmail_indirizzo",
        "ia_servizio",
        "ia_indirizzo",
    ]
