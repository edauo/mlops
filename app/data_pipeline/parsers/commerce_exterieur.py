"""Parser spécialisé pour les flux du commerce extérieur."""

from app.data_pipeline.parsers.sector_common import parse_domain, write_domain

DOMAIN = "Commerce_Exterieur"


def run() -> dict:
    result = parse_domain(DOMAIN)
    write_domain(result)
    return result
