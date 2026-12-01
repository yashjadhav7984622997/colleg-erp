from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.dashboard_index, name='index'),
    path('admin/', views.admin_dashboard, name='admin'),
    path('faculty/', views.faculty_dashboard, name='faculty'),
    path('student/', views.student_dashboard, name='student'),
]
