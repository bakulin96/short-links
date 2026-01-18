"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path

from shortener.views import redirect_by_code

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('shortener.urls')),
    path('r/<str:code>/', redirect_by_code, name='redirect-legacy'),
    re_path(
        r'^(?!(?:api|admin|static|media|health)$)(?P<code>[A-Za-z0-9_-]{6,32})/$',
        redirect_by_code,
        name='redirect',
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
