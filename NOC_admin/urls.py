from django.urls import path
from . import views

urlpatterns = [
    path("qinq/", views.create_qinq, name="create_qinq"),
    path("qinq/delete/<int:pk>/", views.delete_qinq, name="delete_qinq"),
    path("ajax/get_customer_users/", views.get_customer_users, name="get_customer_users"),
    path("ajax/get_vyos_details/", views.get_vyos_details, name="get_vyos_details"),
]
