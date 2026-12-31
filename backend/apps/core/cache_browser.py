"""What the browser may keep: private answers never stay in its cache, which is not encrypted
(DEC-97). The copy for offline use is the app's own, in IndexedDB.

An endpoint whose answer may be kept (the catalogue's images, those of the emails) says so with
its own Cache-Control, left as it is.
"""

# Mailpit too: in test mode it shows everyone's emails (DEC-249).
PRIVATI = ("/api/", "/mailpit/")


class NienteCacheMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        risposta = self.get_response(request)
        if request.path.startswith(PRIVATI) and "Cache-Control" not in risposta:
            risposta["Cache-Control"] = "no-store"
        return risposta
