from django.urls import path
from . import views

app_name = 'attendance'

urlpatterns = [
    path('mark/', views.mark_attendance, name='mark'),
    path('admin/', views.attendance_admin_list, name='admin_list'),
    path('my/', views.student_attendance, name='student_attendance'),
]
