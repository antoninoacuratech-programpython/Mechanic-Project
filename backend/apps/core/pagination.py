from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """Paginação por omissão (05_API_DOCUMENTATION.md §5): 20 por página, máx. 100."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
