"""Single NinjaAPI instance. Every router enforces permissions through apps.permessi."""

from django.conf import settings
from ninja import NinjaAPI
from ninja.security import django_auth

from apps.accounts.api import router as accounts_router
from apps.aggiornamenti.api import router as aggiornamenti_router
from apps.anagrafica.api import router as anagrafica_router
from apps.anagrafica.api_uscita import router as uscita_router
from apps.archivio.api import router as archivio_router
from apps.attesa.api import router as attesa_router
from apps.babbonatale.api import router as babbonatale_router
from apps.bacheca.api import router as bacheca_router
from apps.banca.api import router as banca_router
from apps.buonacaccia.api import router as buonacaccia_router
from apps.cassa.api import router as cassa_router
from apps.cerimonie.api import router as cerimonie_router
from apps.core.api import router as core_router
from apps.diritti.api import router as diritti_router
from apps.dispositivi.api import router as dispositivi_router
from apps.documenti.api import router as documenti_router
from apps.documenti.api_criteri import router as criteri_router
from apps.eventi.api import router as eventi_router
from apps.eventi.api_riunioni import router as riunioni_router
from apps.eventi.api_turni import router as turni_router
from apps.fascicolo.api import router as fascicolo_router
from apps.gruppi_google.api import router as gruppi_google_router
from apps.impersonazione.api import router as impersonazione_router
from apps.importazione.api import router as importazione_router
from apps.impostazioni.api import router as impostazioni_router
from apps.iscrizioni.api import router as iscrizioni_router
from apps.note.api import router as note_router
from apps.notifiche.api import router as notifiche_router
from apps.organizzazione.api import router as organizzazione_router
from apps.organizzazione.api_animali import router as animali_router
from apps.organizzazione.api_riorganizzazione import router as riorganizzazione_router
from apps.permessi.api import router as permessi_router
from apps.privacy.api import router as privacy_router
from apps.progressione.api import router as progressione_router
from apps.progressione.api_consegne import router as consegne_router
from apps.progressione.api_distintivi import router as distintivi_router
from apps.quote.api import router as quote_router
from apps.quote.api_paypal import router as paypal_router
from apps.sanitaria.api import router as sanitaria_router
from apps.sanitaria.api_busta import router as busta_router
from apps.scoutshop.api import router as scoutshop_router
from apps.scoutshop.api_deposito import router as scoutshop_deposito_router
from apps.tribu.api import router as tribu_router
from apps.verbali.api import router as verbali_router

# Session cookie + CSRF only. The store app (Capacitor, DEC-105) would come with a session
# token, which skips the checks of the middlewares (revoked devices, impersonation, replayed
# writes): they must move into the authentication before turning it on.
api = NinjaAPI(
    title="Quaderno di Caccia API",
    version="1",
    urls_namespace="api",
    auth=django_auth,
    # Interactive docs and schema only in development: no public map of the API.
    docs_url="/docs" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
)

api.add_router("/", core_router)
api.add_router("/", accounts_router)
api.add_router("/", organizzazione_router)
api.add_router("/", animali_router)
api.add_router("/", riorganizzazione_router)
api.add_router("/", anagrafica_router)
api.add_router("/", uscita_router)
api.add_router("/", importazione_router)
api.add_router("/", dispositivi_router)
api.add_router("/", sanitaria_router)
api.add_router("/", busta_router)
api.add_router("/", diritti_router)
api.add_router("/", permessi_router)
api.add_router("/", iscrizioni_router)
api.add_router("/", quote_router)
api.add_router("/", paypal_router)
api.add_router("/", cassa_router)
api.add_router("/", eventi_router)
api.add_router("/", riunioni_router)
api.add_router("/", turni_router)
api.add_router("/", buonacaccia_router)
api.add_router("/", impersonazione_router)
# Before progressione, whose `/progressione/{tipo}/{id}` would take its paths.
api.add_router("/", distintivi_router)
api.add_router("/", progressione_router)
api.add_router("/", consegne_router)
api.add_router("/", note_router)
api.add_router("/", fascicolo_router)
api.add_router("/", archivio_router)
api.add_router("/", bacheca_router)
api.add_router("/", documenti_router)
api.add_router("/", criteri_router)
api.add_router("/", notifiche_router)
api.add_router("/", verbali_router)
api.add_router("/", banca_router)
api.add_router("/", babbonatale_router)
api.add_router("/", scoutshop_router)
api.add_router("/", gruppi_google_router)
api.add_router("/", scoutshop_deposito_router)
api.add_router("/", cerimonie_router)
api.add_router("/", impostazioni_router)
api.add_router("/", attesa_router)
api.add_router("/", tribu_router)
api.add_router("/", aggiornamenti_router)
api.add_router("/", privacy_router)
