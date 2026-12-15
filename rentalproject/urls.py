from django.contrib import admin
from django.urls import path, include

handler403 = 'rentals.views.permission_denied'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('', include('rentals.urls')),
]
