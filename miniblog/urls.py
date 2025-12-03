from django.contrib import admin
from django.urls import path, include
from blog.views import SignUpView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),  # login/logout/password views
    path("accounts/signup/", SignUpView.as_view(), name="signup"),
    path("", include("blog.urls")),
    path("api/", include("blog.api_urls")),
]
