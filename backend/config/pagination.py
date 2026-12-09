from django.conf import settings
from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """
    Sends long lists in pages: GET /api/items/?page=2

    The number of items per page is PAGE_SIZE in settings.py (set it in .env).
    The response is { "count", "next", "previous", "results" }.
    """

    def get_page_size(self, request):
        return settings.PAGE_SIZE
