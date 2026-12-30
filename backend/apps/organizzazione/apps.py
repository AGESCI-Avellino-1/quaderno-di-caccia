from django.apps import AppConfig


class OrganizzazioneConfig(AppConfig):
    name = "apps.organizzazione"
    verbose_name = "Organizzazione del gruppo"

    def ready(self) -> None:
        from auditlog.registry import auditlog

        from . import models, segnali  # noqa: F401  the receivers connect on import

        for modello in (
            models.Gruppo,
            models.Unita,
            models.Squadriglia,
            models.AnimaleSquadriglia,
            models.Incarico,
            models.TipoIncarico,
            models.AnnoChiuso,
            models.BozzaSquadriglie,
            models.SquadrigliaInBozza,
            models.MembroInBozza,
            models.EquiparazioneCsq,
        ):
            auditlog.register(modello)
