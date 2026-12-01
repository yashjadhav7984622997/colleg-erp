from django.urls import path
from . import views

app_name = 'examinations'

urlpatterns = [
    path('', views.examination_list, name='list'),
    path('create/', views.examination_create, name='create'),
    path('<int:pk>/edit/', views.examination_edit, name='edit'),
    path('<int:exam_id>/results/', views.result_list, name='results'),
    path('<int:exam_id>/enter-results/', views.enter_results, name='enter_results'),
    path('student/results/', views.student_results, name='student_results'),
]
