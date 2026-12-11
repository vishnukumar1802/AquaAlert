from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "AquaAlert Administration"
admin.site.site_title = "AquaAlert Admin"
admin.site.index_title = "Manage villages, water sources and users"

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("", include("surveillance.urls")),
]
