from django.urls import path
from . import views

app_name = 'faculty'

urlpatterns = [
    path('',                     views.faculty_list,         name='list'),
    path('create/',              views.faculty_create,       name='create'),
    path('<int:pk>/',            views.faculty_detail,       name='detail'),
    path('<int:pk>/edit/',       views.faculty_edit,         name='edit'),
    path('<int:pk>/deactivate/', views.faculty_deactivate,   name='deactivate'),
    path('<int:pk>/activate/',   views.faculty_activate,     name='activate'),
    path('profile/',             views.faculty_profile,      name='profile'),
    path('profile/edit/',        views.faculty_profile_edit, name='profile_edit'),
]
