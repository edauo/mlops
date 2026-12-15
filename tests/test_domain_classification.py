"""Unit tests for the rules that file each parsed series under its Gold domain."""

from collections import Counter

import pytest

from app.data_pipeline.parsers.entrepreneuriat import target_domain
from app.data_pipeline.parsers.sector_common import (
    classify_block,
    parse_domain,
    section_domain,
    section_titles,
)

# A reduced copy of the DEPF "MAJ site(sectoriel)" layout: one data.gov.ma resource
# themed "Agriculture et pêche" that stacks every sector one after the other.
MULTI_SECTOR_SHEET = [
    ["Agriculture et pêche"],                     # 0  sheet title / first sector
    ["", "2004/05", "2005/06", "2006/07"],        # 1  header (campaigns)
    ["1. Agriculture"],                           # 2  numbered sub-section
    ["Céréales", 5391.8, 5583.9, 4845.1],         # 3
    ["", 2005, 2006, 2007],                       # 4  header without title above it
    ["3. Pêche maritime"],                        # 5
    ["Nombre de bateaux (En nombre)", 2970, 2987, 2993],  # 6
    ["(2) Nombre d'abonnés au téléphone rapporté à la population"],  # 7 footnote
    ["Mines"],                                    # 8
    ["", 2005, 2006, 2007],                       # 9
    ["Production marchande", 27254, 27386, 27834],  # 10
    ["Energie et eau"],                           # 11
    ["", 2005, 2006, 2007],                       # 12
    ["Bâtiment et travaux publics"],              # 13
    ["", 2005, 2006, 2007],                       # 14
    ["Transports"],                               # 15
    ["", 2005, 2006, 2007],                       # 16
    ["Tourisme"],                                 # 17
    ["", 2005, 2006, 2007],                       # 18
    ["Télécommunications"],                       # 19
    ["", 2005, 2006, 2007],                       # 20
    ["Assurances", 2005, 2006, 2007],             # 21 title inside the header row
    ["Chiffre d'affaires des sociétés d'assurances", 13157.0, 14731.3, 17721.0],
]
HEADERS = {1, 4, 9, 12, 14, 16, 18, 20, 21}


@pytest.mark.parametrize(("title", "domain"), [
    ("Agriculture et pêche", "Agriculture"),
    ("1. Agriculture", "Agriculture"),
    ("2. Elevage", "Agriculture"),
    ("3. Pêche maritime", "Agriculture"),
    ("Mines", "Industrie"),
    ("Industries de transformation", "Industrie"),
    ("Energie et eau", "Energie"),
    ("Bâtiment et travaux publics", "Construction"),
    ("Transports", "Transport_Logistique"),
    ("Tourisme", "Tourisme"),
    ("Télécommunications", "Numerique"),
    ("Assurances", "Assurances"),
    ("  TOURISME : ", "Tourisme"),
])
def test_section_title_maps_to_gold_domain(title, domain):
    assert section_domain(title) == domain


@pytest.mark.parametrize("label", [
    "Production marchande", "Transport aérien", "Taux d'occupation (En %)",
    "Tourisme interne", "Source : Calcul de la DEPF", "", None, 2005,
])
def test_ordinary_labels_are_not_section_titles(label):
    assert section_domain(label) is None


def test_each_block_of_a_multi_sector_sheet_gets_its_own_domain():
    titles = section_titles(MULTI_SECTOR_SHEET, HEADERS)
    assert 7 not in titles  # a footnote is never a section
    expected = {
        1: ("Agriculture", "Agriculture et pêche"),
        4: ("Agriculture", "Agriculture et pêche"),  # inherits the open sector
        9: ("Industrie", "Mines"),
        12: ("Energie", "Energie et eau"),
        14: ("Construction", "Bâtiment et travaux publics"),
        16: ("Transport_Logistique", "Transports"),
        18: ("Tourisme", "Tourisme"),
        20: ("Numerique", "Télécommunications"),
        21: ("Assurances", "Assurances"),
    }
    for header, result in expected.items():
        assert classify_block(titles, header, "Agriculture") == result, header


def test_single_theme_sheet_keeps_the_resource_domain():
    # "Tourisme interne" or a lone "Tourisme" heading inside a tourism workbook
    # must not re-route anything: only multi-sector sheets are split.
    matrix = [["Tourisme"], ["", 2019, 2020, 2021], ["Nuitées", 1.0, 2.0, 3.0]]
    titles = section_titles(matrix, {1})
    assert classify_block(titles, 1, "Tourisme") == ("Tourisme", "")
    assert classify_block({}, 1, "Commerce_Exterieur") == ("Commerce_Exterieur", "")


@pytest.mark.requires_local_data("data/raw/download_manifest.csv")
def test_agriculture_delivery_contains_only_agricultural_or_fishing_series():
    result = parse_domain("Agriculture")
    agriculture = [row for row in result["silver"] if row["domain"] == "Agriculture"]
    off_topic = ("mines", "energie", "transport", "tourisme", "telecom", "assurance",
                 "ciment", "industries de transformation", "batiment")
    assert agriculture
    assert not [row["indicator_code"] for row in agriculture
                if any(term in row["indicator_code"].replace("_", " ") for term in off_topic)]
    rerouted = Counter(row["domain"] for row in result["silver"] if row["domain"] != "Agriculture")
    assert set(rerouted) == {"Industrie", "Energie", "Construction", "Transport_Logistique",
                             "Tourisme", "Numerique", "Assurances"}
    # Re-routed rows keep their lineage to the Agriculture resource they came from.
    for row in result["silver"]:
        assert row["source_domain"] == "Agriculture"
        assert row["indicator_code"].startswith(row["domain"].lower() + ":")
    for row in result["gold_candidates"]:
        assert row["indicator_key"].startswith(row["domain"].lower() + ":")


@pytest.mark.parametrize(("title", "domain"), [
    ("Compte de patrimoine des entreprises d'assurances et de réassurance", "Assurances"),
    ("Compte de patrimoine des entreprises d’assurances et de réassurance", "Assurances"),
    ("Évolution des placements des entreprises d'assurance", "Assurances"),
    ("Liaisons Data Entreprises", "Entrepreneuriat"),
    ("Répartition de l'investissement et des emplois directs provisoires au titre de l'année 2021",
     "Entrepreneuriat"),
])
def test_entrepreneuriat_resources_are_filed_by_subject(title, domain):
    assert target_domain(title) == domain
