from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """Five records per page by default (ПР 9); a client may ask for up to 100 with ?page_size=."""

    page_size = 5
    page_size_query_param = 'page_size'
    max_page_size = 100
