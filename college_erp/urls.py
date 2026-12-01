from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('apps.accounts.urls', namespace='accounts')),
    path('dashboard/', include('apps.dashboard.urls', namespace='dashboard')),
    path('students/', include('apps.students.urls', namespace='students')),
    path('faculty/', include('apps.faculty.urls', namespace='faculty')),
    path('academics/', include('apps.academics.urls', namespace='academics')),
    path('attendance/', include('apps.attendance.urls', namespace='attendance')),
    path('assignments/', include('apps.assignments.urls', namespace='assignments')),
    path('examinations/', include('apps.examinations.urls', namespace='examinations')),
    path('fees/', include('apps.fees.urls', namespace='fees')),
    path('', __import__('django.views.generic', fromlist=['RedirectView']).RedirectView.as_view(url='/accounts/login/', permanent=False)),
]

handler403 = 'apps.accounts.views.error_403'
handler404 = 'apps.accounts.views.error_404'
handler500 = 'apps.accounts.views.error_500'

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
