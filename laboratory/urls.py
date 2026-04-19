from django.urls import path
from . import views

urlpatterns = [
    path('queue/', views.lab_queue, name='lab_queue'),
    path('request/<int:visit_pk>/', views.lab_request_create, name='lab_request_create'),
    path('result/<int:lab_pk>/', views.lab_result_upload, name='lab_result_upload'),
]
