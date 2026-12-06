"""Parser spécialisé pour les séries de tourisme et d'hébergement."""

from app.data_pipeline.parsers.sector_common import parse_domain, write_domain

DOMAIN = "Tourisme"


def run() -> dict:
    result = parse_domain(DOMAIN)
    write_domain(result)
    return result
