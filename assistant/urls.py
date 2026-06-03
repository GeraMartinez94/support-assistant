from django.urls import path
from .views import AskView, RebuildIndexView, HealthView

urlpatterns = [
    path('ask/', AskView.as_view(), name='ask'),
    path('rebuild-index/', RebuildIndexView.as_view(), name='rebuild-index'),
    path('health/', HealthView.as_view(), name='health'),
]