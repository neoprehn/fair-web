"""Menü-Layout-Umschalter (obere Leiste <-> Seitenleiste) in base.html."""

from django.test import Client
from django.urls import reverse


def test_umschalter_und_seitenleiste_sind_im_markup(django_user_model):
    user = django_user_model.objects.create_user("menue", password="x")
    c = Client()
    c.force_login(user)
    html = c.get(reverse("szenarien:dashboard")).content.decode()
    assert 'id="nav-toggle"' in html
    assert 'id="app-sidebar"' in html
    assert 'data-nav-collapsed' in html
    # Standard ist die klassische Leiste (Zustand kommt erst clientseitig aus localStorage).
    assert "localStorage.getItem('fairNav') === 'side' ? 'side' : 'top'" in html


def test_seitenleiste_zeigt_admin_nur_fuer_staff(django_user_model):
    normal = django_user_model.objects.create_user("normal", password="x")
    c = Client()
    c.force_login(normal)
    sidebar = c.get(reverse("start")).content.decode().split('id="app-sidebar"')[1].split("</aside>")[0]
    assert reverse("admin:index") not in sidebar
