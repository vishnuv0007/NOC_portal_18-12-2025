from django.urls import path
from .import views

urlpatterns = [
    path("", views.wifi_admin_page, name='wifi_admin_page'),
    path("circle_add/", views.circle_add, name='wifi_circle_add'),
    path("ba_add/", views.ba_add, name='wifi_ba_add'),
    path("vyos_add/", views.vyos_add, name='wifi_vyos_add'),
]