"""Content-Security-Policy (CSP) mit Nonce für Inline-Skripte.

Schutzziel: Selbst wenn jemand HTML/JS in eine Seite einschleusen kann (XSS),
führt der Browser nur Skripte aus, die entweder aus ``'self'`` bzw. den
freigegebenen CDN-Pfaden stammen oder das Nonce dieser Anfrage tragen.

Aufbau:

* ``CspMiddleware`` erzeugt je Anfrage ein zufälliges Nonce
  (``request.csp_nonce``) und setzt den Header.
* ``csp`` (Context-Processor) stellt es den Templates als ``{{ csp_nonce }}``
  bereit. Jeder Inline-``<script>`` braucht ``nonce="{{ csp_nonce }}"``.

Betriebsart per ``CSP_MODE`` (siehe ``settings.py``): ``off`` | ``report-only``
(Standard, blockiert nichts, Verstöße nur in der Browser-Konsole) | ``enforce``.

Bewusste Einschränkung: ``style-src`` erlaubt ``'unsafe-inline'`` (viele
``style=``-Attribute, Plotly fügt Styles ein). Das ist deutlich weniger
riskant als Inline-Skripte; die Skript-Kontrolle ist der eigentliche Schutz.
"""

import secrets

from django.conf import settings

# Nur die konkret verwendeten CDN-Pfade (Bootstrap + Plotly), nicht das ganze CDN.
CDN_BOOTSTRAP = "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/"
CDN_PLOTLY = "https://cdn.jsdelivr.net/npm/plotly.js-dist-min@2.35.2/"

HEADER_ENFORCE = "Content-Security-Policy"
HEADER_REPORT_ONLY = "Content-Security-Policy-Report-Only"


def build_policy(nonce: str) -> str:
    """Baut den Policy-String für ein Nonce."""
    direktiven = [
        "default-src 'self'",
        f"script-src 'self' 'nonce-{nonce}' {CDN_BOOTSTRAP} {CDN_PLOTLY}",
        f"style-src 'self' 'unsafe-inline' {CDN_BOOTSTRAP}",
        "img-src 'self' data: blob:",
        "font-src 'self' data:",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
    return "; ".join(direktiven)


class CspMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.csp_nonce = secrets.token_urlsafe(16)
        response = self.get_response(request)

        modus = str(getattr(settings, "CSP_MODE", "report-only")).strip().lower()
        if modus == "off":
            return response
        # Nur ein ausdrückliches "off" schaltet ab. Ein Tippfehler (z. B. "enforced")
        # fällt auf "report-only" zurück statt still ohne Header zu laufen.
        header = HEADER_ENFORCE if modus == "enforce" else HEADER_REPORT_ONLY

        # Eine bereits gesetzte Policy (z. B. gezielt von einer View) nicht überschreiben.
        if header not in response:
            response[header] = build_policy(request.csp_nonce)
        return response


def csp(request):
    """Context-Processor: ``{{ csp_nonce }}`` für Inline-Skripte."""
    return {"csp_nonce": getattr(request, "csp_nonce", "")}
