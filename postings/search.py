"""Shared plain PostgreSQL full-text ranking for synthetic posting consumers."""
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector


def ranked_matches(queryset, query_text):
    # Parameters carry plain text, never user-supplied tsquery syntax.
    query = SearchQuery(query_text, search_type="plain", config="simple")
    vector = (SearchVector("title", weight="A", config="simple")
              + SearchVector("employer_name", weight="B", config="simple")
              + SearchVector("description_text", weight="C", config="simple"))
    return (queryset.alias(search_vector=vector).filter(search_vector=query)
            .annotate(rank=SearchRank(vector, query)).order_by("-rank", "pk"))
