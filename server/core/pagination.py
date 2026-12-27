from rest_framework.pagination import PageNumberPagination


class ListPages(PageNumberPagination):
    page_size = 24
    max_page_size = 100
    page_size_query_param = "size"
