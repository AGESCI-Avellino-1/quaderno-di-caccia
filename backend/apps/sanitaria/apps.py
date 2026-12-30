from django.apps import AppConfig


class SanitariaConfig(AppConfig):
    name = "apps.sanitaria"
    verbose_name = "Dati sanitari"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from apps.core.storico import campi_riservati

        from . import models

        # Who changed which field and when, never the values (DEC-583).
        auditlog.register(
            models.InformazioniSanitarie,
            **campi_riservati(
                models.InformazioniSanitarie,
                in_chiaro=(
                    "inserite_da",
                    "dati_modificati_il",
                    "firmata_il",
                    "prescrizione_consegnata_il",
                ),
            ),
        )
        for modello in (models.Allergia, models.Farmaco, models.ReperibilitaEvento):
            auditlog.register(modello, **campi_riservati(modello))
        # The original file name may carry the person's name, the Drive's id leads to the
        # scan: out of the audit log.
        auditlog.register(
            models.AllegatoSanitario, exclude_fields=["nome_file", "file", "id_drive"]
        )
