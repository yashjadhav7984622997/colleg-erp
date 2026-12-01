from django.urls import path
from . import views

app_name = 'assignments'

urlpatterns = [
    # Admin
    path('admin/',                              views.assignment_list_admin,       name='admin_list'),
    path('admin/create/',                       views.assignment_create_admin,     name='create_admin'),
    path('admin/<int:pk>/submissions/',         views.assignment_submissions_admin,name='admin_submissions'),
    # Faculty
    path('faculty/',                            views.assignment_list_faculty,     name='faculty_list'),
    path('faculty/create/',                     views.assignment_create,           name='create'),
    path('faculty/<int:pk>/submissions/',       views.assignment_submissions,      name='submissions'),
    path('faculty/submission/<int:pk>/evaluate/', views.evaluate_submission,       name='evaluate'),
    # Student
    path('student/',                            views.assignment_list_student,     name='student_list'),
    path('student/<int:pk>/submit/',            views.submit_assignment,           name='submit'),
]
