from rest_framework.routers import SimpleRouter

from .views import CategoryViewSet, ItemViewSet, LocationViewSet

router = SimpleRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("locations", LocationViewSet, basename="location")
router.register("items", ItemViewSet, basename="item")

urlpatterns = router.urls
