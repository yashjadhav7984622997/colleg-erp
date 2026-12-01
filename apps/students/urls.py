from django.urls import path
from . import views

app_name = 'students'

urlpatterns = [
    path('',                        views.student_list,         name='list'),
    path('create/',                 views.student_create,       name='create'),
    path('<int:pk>/',               views.student_detail,       name='detail'),
    path('<int:pk>/edit/',          views.student_edit,         name='edit'),
    path('<int:pk>/deactivate/',    views.student_deactivate,   name='deactivate'),
    path('<int:pk>/activate/',      views.student_activate,     name='activate'),
    path('profile/',                views.student_profile,      name='profile'),
    path('profile/edit/',           views.student_profile_edit, name='profile_edit'),
]
