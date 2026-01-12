from django.contrib import admin
from django.urls import path,include
from django.conf import settings
from django.conf.urls.static import static

from django.conf import settings
from django.conf.urls.static import static
from drf_yasg import openapi
from rest_framework import permissions
from drf_yasg.views import get_schema_view




schema_view = get_schema_view(
   openapi.Info(
      title="Rongever API",
      default_version='v1',
      description="--",
      terms_of_service="--",
      contact=openapi.Contact(email="masipulislam@gmail.com"),
      license=openapi.License(name="MIT License"),
   ),
   public=True,
   permission_classes=(permissions.AllowAny,),
)



urlpatterns = [
   path('admin/', admin.site.urls),
   path('api/', include("mainapp.urls")),
   path('api/auth/', include("authentications.urls")),
   path('api/payment/', include("payment.urls")),
   path('api/va/', include("mainapp.urls")),
   path('api/dashboard/', include("dashboard.urls")),
   path('api/support/', include("support_chat.urls")),
   path('api/notifications/', include("notifications.urls")),
   path('api/blog/', include("blog_post.urls")),
   path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='swagger-docs'),
]

if settings.DEBUG:
   urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
