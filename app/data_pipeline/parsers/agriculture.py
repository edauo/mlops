"""Parser spécialisé pour les séries agricoles et halieutiques."""

from app.data_pipeline.parsers.sector_common import parse_domain, write_domain

DOMAIN = "Agriculture"


def run() -> dict:
    result = parse_domain(DOMAIN)
    write_domain(result)
    return result
