from django.urls import path
from . import views

urlpatterns = [
    path('', views.billing_dashboard, name='billing_dashboard'),
    path('payments/', views.payment_list, name='payment_list'),
    path('payments/create/<int:visit_pk>/', views.payment_create, name='payment_create'),
    path('payments/<int:pk>/confirm/', views.payment_confirm, name='payment_confirm'),
    path('payments/<int:pk>/receipt/', views.payment_receipt, name='payment_receipt'),
]
