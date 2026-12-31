"""The medical form (DEC-48…DEC-55, DEC-192…).

Medicines, allergies, intolerances and non-medical dietary needs were anticipated to
phase 1, because the capi need them offline at camp (DEC-55, DEC-95): only those go
offline. Phase 5 adds the rest of the AGESCI form (tessera sanitaria, emergency contact,
tetanus, further notes), the optional fields (DEC-49), the date of the last paper
signature and of the prescription handed over (DEC-52, DEC-54), the emergency contact
for a single event (DEC-53) and the print of the official form (DEC-51).
"""

from django.conf import settings
from django.db import models

from apps.anagrafica.models import Persona
from apps.core.models import ModelloTracciato


class InseritoDa(models.TextChoices):
    """Who wrote the data (DEC-50, DEC-55): parents or the adult member in the app,
    or a capo transcribing the signed paper form."""

    GENITORE = "GENITORE", "Genitore"
    INTERESSATO = "INTERESSATO", "L'interessato (maggiorenne)"
    CAPO = "CAPO", "Capo (trascritto dalla scheda cartacea)"


class InformazioniSanitarie(ModelloTracciato):
    persona = models.OneToOneField(
        Persona, on_delete=models.CASCADE, related_name="informazioni_sanitarie"
    )
    # "Nessuna" is a statement, different from "not filled in yet": at camp the capo
    # must know which of the two it is.
    nessuna_allergia = models.BooleanField(default=False)
    nessun_farmaco = models.BooleanField(default=False)
    # Non-medical dietary needs (vegetarian, no pork…), DEC-49. A religious need is a
    # special category of data: kept here, with the same access rules and log as health
    # data (DEC-135). The form asks for the need, not the reason.
    esigenze_alimentari = models.CharField(max_length=300, blank=True)
    aggiornate_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    inserite_da = models.CharField(max_length=12, choices=InseritoDa.choices)
    # The rest of the form (DEC-48, DEC-289). The emergency contact is the form's
    # "contatto di fiducia", replaced for one event by ReperibilitaEvento (DEC-53).
    tessera_sanitaria = models.CharField(max_length=30, blank=True)
    reperibilita_nome = models.CharField(max_length=120, blank=True)
    reperibilita_telefono = models.CharField(max_length=30, blank=True)
    antitetanica = models.BooleanField(null=True, blank=True)
    note_sanitarie = models.TextField(blank=True)
    # Optional, with their own consent line on the print (DEC-49, DEC-51).
    gruppo_sanguigno = models.CharField(max_length=10, blank=True)
    # The doctor (DEC-289): name and phone apart.
    medico_curante = models.CharField(max_length=200, blank=True)
    medico_telefono = models.CharField(max_length=30, blank=True)
    altre_vaccinazioni = models.CharField(max_length=300, blank=True)
    # The group's form (DEC-289): four yes/no questions with the details when yes.
    # None = not answered yet.
    patologie = models.BooleanField(null=True, blank=True)
    patologie_dettaglio = models.CharField(max_length=300, blank=True)
    interventi = models.BooleanField(null=True, blank=True)
    interventi_dettaglio = models.CharField(max_length=300, blank=True)
    disturbi_sonno = models.BooleanField(null=True, blank=True)
    disturbi_sonno_dettaglio = models.CharField(max_length=300, blank=True)
    occhiali = models.BooleanField(null=True, blank=True)
    occhiali_dettaglio = models.CharField(max_length=300, blank=True)
    # The five kinds of allergy of the form, each answered yes or no (None: not yet);
    # the items of a "yes" are in `allergie` with that `tipo`.
    allergie_farmaci = models.BooleanField(null=True, blank=True)
    allergie_alimentari = models.BooleanField(null=True, blank=True)
    intolleranze_alimentari = models.BooleanField(null=True, blank=True)
    allergie_insetti = models.BooleanField(null=True, blank=True)
    allergie_ambientali = models.BooleanField(null=True, blank=True)
    # A life-saving medicine (adrenaline…) handed to the capi before leaving.
    farmaco_salvavita = models.BooleanField(null=True, blank=True)
    antitetanica_data = models.DateField(null=True, blank=True)
    # Over-the-counter medicines for small ailments, after a phone call when possible.
    farmaci_da_banco = models.BooleanField(null=True, blank=True)
    # When the health data last changed (not the signature dates): a form signed
    # before that must be signed again (DEC-52).
    dati_modificati_il = models.DateTimeField(null=True, blank=True)
    # Paper stays paper: the app records only the dates (DEC-52, DEC-54), entered by
    # the unit staff or a capogruppo (DEC-193).
    firmata_il = models.DateField(null=True, blank=True)
    prescrizione_consegnata_il = models.DateField(null=True, blank=True)
    firma_registrata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    @property
    def da_rifirmare(self) -> bool:
        if self.firmata_il is None or self.dati_modificati_il is None:
            return False
        from django.utils import timezone

        return timezone.localdate(self.dati_modificati_il) > self.firmata_il

    class Meta:
        verbose_name = "informazioni sanitarie essenziali"
        verbose_name_plural = "informazioni sanitarie essenziali"

    def __str__(self) -> str:
        return f"Informazioni sanitarie di {self.persona}"


class TipoAllergia(models.TextChoices):
    """The five kinds of the group's form (DEC-289). INTOLLERANZA keeps its old value;
    the old ALLERGIA became ALIMENTARE (migration 0004)."""

    FARMACI = "FARMACI", "Allergia a farmaci"
    ALIMENTARE = "ALIMENTARE", "Allergia alimentare"
    INTOLLERANZA = "INTOLLERANZA", "Intolleranza alimentare"
    INSETTI = "INSETTI", "Allergia a punture d'insetto"
    AMBIENTALE = "AMBIENTALE", "Allergia ambientale"


# The yes/no field of each kind (DEC-289).
CAMPO_DEL_TIPO = {
    TipoAllergia.FARMACI: "allergie_farmaci",
    TipoAllergia.ALIMENTARE: "allergie_alimentari",
    TipoAllergia.INTOLLERANZA: "intolleranze_alimentari",
    TipoAllergia.INSETTI: "allergie_insetti",
    TipoAllergia.AMBIENTALE: "allergie_ambientali",
}


class Gravita(models.TextChoices):
    """Degree of reaction (DEC-48)."""

    LIEVE = "LIEVE", "Lieve"
    MODERATA = "MODERATA", "Moderata"
    GRAVE = "GRAVE", "Grave (rischio per la vita)"


class Allergia(models.Model):
    informazioni = models.ForeignKey(
        InformazioniSanitarie, on_delete=models.CASCADE, related_name="allergie"
    )
    tipo = models.CharField(max_length=12, choices=TipoAllergia.choices)
    sostanza = models.CharField(max_length=120, help_text="Alimento, farmaco, insetto, polline…")
    gravita = models.CharField(max_length=8, choices=Gravita.choices)
    reazione = models.CharField(max_length=300, blank=True, help_text="Cosa succede.")
    cosa_fare = models.CharField(
        max_length=300, blank=True, help_text="Es. «adrenalina autoiniettabile nello zaino»."
    )

    class Meta:
        verbose_name = "allergia o intolleranza"
        verbose_name_plural = "allergie e intolleranze"
        ordering = ["pk"]

    def __str__(self) -> str:
        # Never what it is: this goes in the audit log as the record's description (DEC-583).
        return "Allergia o intolleranza"


class Farmaco(models.Model):
    """Ongoing treatment (DEC-48: farmaco, posologia, orari, autonomia)."""

    informazioni = models.ForeignKey(
        InformazioniSanitarie, on_delete=models.CASCADE, related_name="farmaci"
    )
    nome = models.CharField(max_length=120)
    posologia = models.CharField(max_length=200)
    orari = models.CharField(max_length=200, blank=True)
    autonomo = models.BooleanField(
        default=False, help_text="Il ragazzo/a assume il farmaco da solo, senza un capo."
    )
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        verbose_name = "farmaco"
        verbose_name_plural = "farmaci"
        ordering = ["pk"]

    def __str__(self) -> str:
        return "Farmaco"  # as Allergia: the name stays out of the audit log


class ReperibilitaEvento(ModelloTracciato):
    """The emergency contact for one camp or outing, instead of the yearly one
    (DEC-53): the print for that event uses it."""

    persona = models.ForeignKey(Persona, on_delete=models.CASCADE, related_name="+")
    evento = models.ForeignKey("eventi.Evento", on_delete=models.CASCADE, related_name="+")
    nome = models.CharField(max_length=120)
    telefono = models.CharField(max_length=30)
    registrata_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "reperibilità per un evento"
        verbose_name_plural = "reperibilità per un evento"
        constraints = [
            models.UniqueConstraint(
                fields=["persona", "evento"], name="una_reperibilita_per_evento"
            )
        ]

    def __str__(self) -> str:
        return f"Reperibilità di {self.persona} per {self.evento}"


class TipoAllegatoSanitario(models.TextChoices):
    """The documents attached to the form (DEC-290), and the signed form itself."""

    TESSERA = "TESSERA", "Tessera sanitaria o codice fiscale"
    DOCUMENTO = "DOCUMENTO", "Documento d'identità del ragazzo/a o dell'interessato"
    DOCUMENTO_GENITORE = "DOC_GENITORE", "Documento d'identità del genitore che firma"
    SCHEDA_FIRMATA = "SCHEDA", "Scheda sanitaria firmata"


class SalvatoSu(models.TextChoices):
    DRIVE = "DRIVE", "Drive del gruppo"
    COMPUTER = "COMPUTER", "Computer del capo"


class AllegatoSanitario(ModelloTracciato):
    """A scan uploaded with the medical form (DEC-290): kept on the server only until a
    capo verifies it and saves it on the group's Drive or on their computer; then the
    file is deleted and only who verified it, when and where stays. Never in the admin;
    every read goes to the access log (DEC-101)."""

    persona = models.ForeignKey(Persona, on_delete=models.CASCADE, related_name="allegati_sanitari")
    tipo = models.CharField(max_length=12, choices=TipoAllegatoSanitario.choices)
    # Empty once verified.
    file = models.FileField(upload_to="sanitarie/%Y/", blank=True)
    nome_file = models.CharField(max_length=200)
    tipo_contenuto = models.CharField(max_length=40)
    caricato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    verificato_il = models.DateTimeField(null=True, blank=True)
    verificato_da = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    salvato_su = models.CharField(max_length=10, choices=SalvatoSu.choices, blank=True)
    # The file on the group's Drive, read again only for the envelope for the hospital
    # (DEC-595); empty for those saved before, found by name the first time.
    id_drive = models.CharField(max_length=100, blank=True)
    # Its neutral name there; empty for those saved before, named after the person.
    nome_drive = models.CharField(max_length=100, blank=True)

    class Meta:
        verbose_name = "allegato della scheda sanitaria"
        verbose_name_plural = "allegati della scheda sanitaria"
        ordering = ["creato_il"]

    def __str__(self) -> str:
        return f"{self.get_tipo_display()} di {self.persona}"
