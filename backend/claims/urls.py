from rest_framework.routers import SimpleRouter

from .views import ClaimViewSet, ItemReturnViewSet, NotificationViewSet

router = SimpleRouter()
router.register("claims", ClaimViewSet, basename="claim")
router.register("returns", ItemReturnViewSet, basename="return")
router.register("notifications", NotificationViewSet, basename="notification")

urlpatterns = router.urls
