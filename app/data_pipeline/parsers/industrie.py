"""Parser spécialisé pour les séries de l'industrie et des mines."""

from app.data_pipeline.parsers.sector_common import parse_domain, write_domain

DOMAIN = "Industrie"


def run() -> dict:
    result = parse_domain(DOMAIN)
    write_domain(result)
    return result
