"""Shared plain PostgreSQL full-text ranking for synthetic posting consumers."""
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db.models import FloatField
from django.db.models.functions import Cast


def ranked_matches(queryset, query_text):
    # Parameters carry plain text, never user-supplied tsquery syntax.
    query = SearchQuery(query_text, search_type="plain", config="simple")
    vector = (SearchVector("title", weight="A", config="simple")
              + SearchVector("employer_name", weight="B", config="simple")
              + SearchVector("description_text", weight="C", config="simple"))
    # ts_rank returns float4. Widen before transport so its text representation
    # round-trips through a signed float8 keyset boundary without skipping ties.
    rank = Cast(SearchRank(vector, query), output_field=FloatField())
    return (queryset.alias(search_vector=vector).filter(search_vector=query)
            .annotate(rank=rank).order_by("-rank", "pk"))
