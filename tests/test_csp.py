"""Tests für die Content-Security-Policy (config/csp.py)."""

import re
from pathlib import Path

from django.conf import settings as django_settings
from django.test import Client
from django.urls import reverse

TEMPLATES = Path(django_settings.BASE_DIR) / "templates"


def _direktive(policy: str, name: str) -> str:
    for teil in policy.split(";"):
        teil = teil.strip()
        if teil == name or teil.startswith(name + " "):
            return teil
    return ""


def test_enforce_setzt_policy_mit_nonce(settings):
    settings.CSP_MODE = "enforce"
    resp = Client().get(reverse("login"))
    policy = resp.headers["Content-Security-Policy"]
    assert "Content-Security-Policy-Report-Only" not in resp.headers

    script_src = _direktive(policy, "script-src")
    assert re.search(r"'nonce-[A-Za-z0-9_-]{16,}'", script_src)
    # Die eigentliche Schutzwirkung: keine Inline-/Eval-Freigabe für Skripte.
    assert "'unsafe-inline'" not in script_src
    assert "'unsafe-eval'" not in policy
    # Nur die konkret genutzten CDN-Pfade, nicht das ganze CDN.
    assert "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/" in script_src
    assert "https://cdn.jsdelivr.net/npm/plotly.js-dist-min@2.35.2/" in script_src
    assert "https://cdn.jsdelivr.net " not in script_src + " "

    assert "object-src 'none'" in policy
    assert "base-uri 'self'" in policy
    assert "form-action 'self'" in policy
    assert "frame-ancestors 'none'" in policy


def test_report_only_ist_standard_und_blockiert_nichts(settings):
    settings.CSP_MODE = "report-only"
    resp = Client().get(reverse("login"))
    assert "Content-Security-Policy-Report-Only" in resp.headers
    assert "Content-Security-Policy" not in resp.headers


def test_modus_off_setzt_keinen_header(settings):
    settings.CSP_MODE = "off"
    resp = Client().get(reverse("login"))
    assert "Content-Security-Policy" not in resp.headers
    assert "Content-Security-Policy-Report-Only" not in resp.headers


def test_unbekannter_modus_faellt_auf_report_only_zurueck(settings):
    # Tippfehler dürfen die CSP nicht still abschalten (fail-open).
    for wert in ("enforced", "", "aus", "True"):
        settings.CSP_MODE = wert
        resp = Client().get(reverse("login"))
        assert "Content-Security-Policy-Report-Only" in resp.headers, wert
        assert "Content-Security-Policy" not in resp.headers, wert


def test_modus_wird_normalisiert(settings):
    settings.CSP_MODE = "  Enforce "
    resp = Client().get(reverse("login"))
    assert "Content-Security-Policy" in resp.headers
    settings.CSP_MODE = "OFF"
    resp = Client().get(reverse("login"))
    assert "Content-Security-Policy" not in resp.headers
    assert "Content-Security-Policy-Report-Only" not in resp.headers


def test_context_processor_liefert_das_nonce_der_anfrage():
    from django.test import RequestFactory

    from config.csp import csp

    request = RequestFactory().get("/")
    request.csp_nonce = "abc123"
    assert csp(request) == {"csp_nonce": "abc123"}
    # Ohne Middleware (z. B. render_to_string ohne Request) leer statt Fehler.
    assert csp(RequestFactory().get("/")) == {"csp_nonce": ""}


def test_nonce_wechselt_je_anfrage_und_steht_im_html(settings, client):
    settings.CSP_MODE = "enforce"
    r1 = client.get("/")
    r2 = client.get("/")
    n1 = re.search(r"'nonce-([^']+)'", r1.headers["Content-Security-Policy"]).group(1)
    n2 = re.search(r"'nonce-([^']+)'", r2.headers["Content-Security-Policy"]).group(1)
    assert n1 != n2

    html = r1.content.decode()
    inline = re.findall(r"<script(?![^>]*\bsrc=)([^>]*)>", html)
    assert inline, "Startseite sollte Inline-Skripte enthalten"
    for attrs in inline:
        if 'type="application/json"' in attrs:
            continue
        assert f'nonce="{n1}"' in attrs


def test_alle_templates_inline_skripte_haben_nonce():
    """Wächter: neue Inline-Skripte ohne Nonce würden unter enforce blockiert."""
    fehler = []
    for pfad in TEMPLATES.rglob("*.html"):
        text = pfad.read_text(encoding="utf-8")
        for m in re.finditer(r"<script\b([^>]*)>", text):
            attrs = m.group(1)
            if re.search(r"\bsrc=", attrs) or 'type="application/json"' in attrs:
                continue
            if 'nonce="{{ csp_nonce }}"' not in attrs:
                zeile = text.count("\n", 0, m.start()) + 1
                fehler.append(f"{pfad.relative_to(TEMPLATES)}:{zeile}")
    assert not fehler, "Inline-<script> ohne nonce: " + ", ".join(fehler)


def test_keine_inline_event_handler_oder_javascript_urls():
    """Wächter: onclick= & Co. und javascript:-URLs würden unter enforce blockiert."""
    fehler = []
    for pfad in TEMPLATES.rglob("*.html"):
        for nr, zeile in enumerate(pfad.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"\son[a-z]+\s*=\s*[\"']", zeile) or "javascript:" in zeile:
                fehler.append(f"{pfad.relative_to(TEMPLATES)}:{nr}")
    assert not fehler, "Inline-Event-Handler/javascript:-URLs: " + ", ".join(fehler)
