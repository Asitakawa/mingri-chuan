from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from core.views import health

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('core.urls')),
    path('health/', health, name='health'),
    path('', RedirectView.as_view(url='/api/site/', permanent=False)),
]
