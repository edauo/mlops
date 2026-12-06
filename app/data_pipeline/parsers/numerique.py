"""Parser for annual digital-access and telecommunications indicators."""

from pathlib import Path
import re

from app.data_pipeline.parsers._common import observation, run, text, year


def quarter(value):
    match = re.fullmatch(r"T([1-4])-(\d{4})", text(value))
    return f"{match.group(2)}-Q{match.group(1)}" if match else None


def parse(path: Path, meta: dict, sheets_found):
    records = []
    for sheet, matrix in sheets_found:
        if not matrix:
            continue
        # Simple annual bandwidth table, including deployed values only if numeric.
        if "bande passante" in sheet.casefold():
            for row_no, row in enumerate(matrix[1:], 2):
                period = year(row[0]) if row else None
                if not period:
                    continue
                for col, label, unit in ((2, "Bande passante Internet internationale utilisée", "Gb/s"),
                                         (3, "Bande passante Internet internationale déployée", "Gb/s")):
                    value = row[col - 1] if len(row) >= col else None
                    if isinstance(value, (int, float)):
                        records.append(observation("Numerique", meta, sheet, row_no, col,
                            label, float(value), unit, "annual", period,
                            {"geography": "Maroc"}, "stock"))
        # Internet access park, quarterly rows A-R; preserve provider/technology components.
        if "parc_internet" in sheet.casefold() and len(matrix) >= 21:
            header_at = next((idx for idx, row in enumerate(matrix)
                              if text(row[0]).casefold().startswith("période")), None)
            if header_at is not None:
                descriptions = {text(matrix[idx][0]): text(matrix[idx][1])
                                for idx in range(min(header_at, 18))
                                if len(matrix[idx]) > 1 and text(matrix[idx][0])}
                for row_no, row in enumerate(matrix[header_at + 1:], header_at + 2):
                    period = quarter(row[0]) if row else None
                    if not period:
                        continue
                    for col in range(2, min(len(row), 19) + 1):
                        code = text(matrix[header_at][col - 1])
                        label = descriptions.get(code, "")
                        raw_value = row[col - 1]
                        if not label or not isinstance(raw_value, (int, float)):
                            continue
                        unit_match = re.search(r"\(([^()]*)\)", label)
                        unit = unit_match.group(1).strip() if unit_match else "unit source non précisée"
                        measure = "rate" if "taux" in label.casefold() else "stock"
                        value = float(raw_value)
                        issue = ""
                        if measure == "rate" and "penetration" in label.casefold():
                            value *= 100
                            issue = "Fraction source convertie en pourcentage (taux de pénétration)"
                            unit = "%"
                        elif unit == "unit source non précisée":
                            issue = "Unité non fournie dans l'en-tête; à valider avant Gold"
                        item = observation("Numerique", meta, sheet, row_no, col, label,
                            value, unit, "quarterly", period, {"series_code": code}, measure,
                            issue=issue if unit != "%" or measure != "rate" else "")
                        if issue and measure == "rate":
                            item["value_raw"] = f"fraction_source={raw_value}; converted_to_percent"
                        records.append(item)
        # Quality-of-service indicators: the source uses fractions for rates despite % labels.
        if "qos" in sheet.casefold():
            descriptions = [(text(row[0]), text(row[1])) for row in matrix
                            if len(row) > 1 and text(row[0])]
            header_at = next((idx for idx, row in enumerate(matrix)
                              if text(row[0]).casefold() == "donnée"), None)
            if header_at is not None:
                for row_no, row in enumerate(matrix[header_at + 1:], header_at + 2):
                    period = year(row[0]) if row else None
                    if not period:
                        continue
                    for col in range(2, len(matrix[header_at]) + 1):
                        code = text(matrix[header_at][col - 1])
                        family = code.split("-")[0]
                        campaign_word = "nationale" if code.endswith("CN") else "campagnes événementielles"
                        definition = next((label for source_code, label in descriptions
                            if source_code.split("-")[0] == family and campaign_word in label.casefold()), "")
                        raw_value = row[col - 1] if col <= len(row) else None
                        if not definition or not isinstance(raw_value, (int, float)):
                            continue
                        unit_match = re.search(r"\(([^()]*)\)", definition)
                        unit = unit_match.group(1).strip() if unit_match else "unit source non précisée"
                        value = float(raw_value)
                        measure = "rate" if "taux" in definition.casefold() else "measure"
                        issue = ""
                        if measure == "rate" and value <= 1:
                            value *= 100
                            unit = "%"
                            issue = "Fraction source convertie en pourcentage selon la définition de l'indicateur"
                        item = observation("Numerique", meta, sheet, row_no, col, definition,
                            value, unit, "annual", period, {"indicator_code_source": code}, measure,
                            issue=issue if measure != "rate" else "")
                        if issue:
                            item["value_raw"] = f"fraction_source={raw_value}; converted_to_percent"
                        records.append(item)
        # Quarterly telecommunication tariffs with separate mobile and Internet measures.
        if "arpm_facture" in sheet.casefold() and len(matrix) > 4:
            labels = {text(matrix[idx][0]): text(matrix[idx][1]) for idx in range(2)
                      if len(matrix[idx]) > 1 and text(matrix[idx][0])}
            for row_no, row in enumerate(matrix[4:], 5):
                period = quarter(row[0]) if row else None
                if not period:
                    continue
                for col, code in ((2, "A"), (3, "B")):
                    value = row[col - 1] if col <= len(row) else None
                    if not isinstance(value, (int, float)):
                        continue
                    label = labels.get(code, code)
                    unit = "DHHT/min" if code == "A" else "DHHT/month"
                    records.append(observation("Numerique", meta, sheet, row_no, col, label,
                        float(value), unit, "quarterly", period, {"series_code": code}, "currency_rate"))
        # Operator series: annual headers are in row 4; the multi-year average is omitted.
        if "télécommunications" in sheet.casefold() and len(matrix) > 4:
            header = matrix[3]
            years = [(col + 1, year(value)) for col, value in enumerate(header) if year(value)]
            group = ""
            for row_no, row in enumerate(matrix[4:], 5):
                label = text(row[0]) if row else ""
                if not label:
                    continue
                if not any(isinstance(row[col - 1], (int, float)) for col, _ in years if col <= len(row)):
                    group = label
                    continue
                unit = ""
                match = re.search(r"\(([^()]*)\)", label)
                if match:
                    unit = match.group(1).strip()
                if not unit:
                    # Use explicit unit-bearing parent category where present.
                    group_match = re.search(r"\(([^()]*)\)", group)
                    unit = group_match.group(1).strip() if group_match else ""
                if not unit:
                    continue
                for col, period in years:
                    if col <= len(row) and isinstance(row[col - 1], (int, float)):
                        records.append(observation("Numerique", meta, sheet, row_no, col,
                            label, float(row[col - 1]), unit, "annual", period,
                            {"series_group": group}, "rate" if "%" in unit else "measure"))
        # Unambiguous quarterly telecom usage tables are included as digital access indicators.
        if "trafic voix" in sheet.casefold() and len(matrix) > 4:
            labels = {text(matrix[i][0]): text(matrix[i][1]) for i in range(min(3, len(matrix))) if len(matrix[i]) > 1}
            code_to_label = {key: val for key, val in labels.items() if key in {"A", "B", "C"}}
            for row_no, row in enumerate(matrix[5:], 6):
                period_raw = text(row[0]) if row else ""
                match = re.fullmatch(r"T([1-4])-(\d{4})", period_raw)
                if not match:
                    continue
                period = f"{match.group(2)}-Q{match.group(1)}"
                for col in range(2, 5):
                    value = row[col - 1] if len(row) >= col else None
                    if isinstance(value, (int, float)) and col - 2 < len(code_to_label):
                        label = list(code_to_label.values())[col - 2]
                        unit_match = re.search(r"\(([^()]*)\)", label)
                        unit = unit_match.group(1) if unit_match else "unit source non précisée"
                        records.append(observation("Numerique", meta, sheet, row_no, col,
                            label, float(value), unit, "quarterly", period, {}, "flow"))
    if not records:
        return [], "Ressource non temporelle ou schéma non certifiable (répertoires d'administrations, QoS sans période exploitable, ou feuilles de parc non documentées)."
    return records, ""


def build(root: Path | None = None):
    return run(root or Path(__file__).resolve().parents[3], "Numerique", parse)
