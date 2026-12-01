from django.urls import path
from . import views

app_name = 'fees'

urlpatterns = [
    path('', views.fee_list, name='list'),
    path('create/', views.fee_create, name='create'),
    path('<int:pk>/', views.fee_detail, name='detail'),
    path('<int:fee_id>/payment/', views.record_payment, name='record_payment'),
    path('student/', views.student_fees, name='student_fees'),
]
