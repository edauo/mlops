"""Parcours d'accompagnement : profils, questions guidées et synthèse.

Le parcours ne passe pas par l'analyse en langage naturel du chat. Chaque question guidée
est traduite ici, de façon déterministe, en une requête « Expliquer ce graphe »
(``POST /api/assistant/explain-chart``) : des séries Gold identifiées par domaine,
indicateur et ventilation. Le backend relit Gold, calcule les statistiques et le LLM
rédige sous contrôle des chiffres. Toutes les données viennent de data.gov.ma.

Le module n'accède ni à la base ni au LLM : il décrit le parcours et assemble la
synthèse à partir des réponses déjà calculées.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.assistant.chart_explainer import ExplainChartRequest
from app.finance import SimulationResponse

router = APIRouter(prefix="/api/journey", tags=["Parcours d'accompagnement"])

ProfileId = Literal["porteur", "diplome"]

# --------------------------------------------------------------------------- référentiels

# Libellés exacts de la géographie CNSS dans Gold -> libellé affiché.
REGIONS = {
    "Casablanca-Settat": "Casablanca-Settat",
    "Rabat-Sale-Kenitra": "Rabat-Salé-Kénitra",
    "Marrakech-Safi": "Marrakech-Safi",
    "Fes-Meknes": "Fès-Meknès",
    "Tanger-Tetouan-Al Hoceima": "Tanger-Tétouan-Al Hoceïma",
    "Souss-Massa": "Souss-Massa",
    "Oriental": "Oriental",
    "Beni Mellal-Khenifra": "Béni Mellal-Khénifra",
    "Draa-Tafilalet": "Drâa-Tafilalet",
    "Guelmim-Oued Noun": "Guelmim-Oued Noun",
    "Laayoune-Sakia El Hamra": "Laâyoune-Sakia El Hamra",
    "Dakhla-Oued Ed-Dahab": "Dakhla-Oued Eddahab",
}

# Ville de l'indice des prix (IPC mensuel HCP) retenue pour chaque région.
REGION_PRICE_CITY = {
    "Casablanca-Settat": "Casablanca", "Rabat-Sale-Kenitra": "Rabat", "Marrakech-Safi": "Marrakech",
    "Fes-Meknes": "Fès", "Tanger-Tetouan-Al Hoceima": "Tanger", "Souss-Massa": "Agadir",
    "Oriental": "Oujda", "Beni Mellal-Khenifra": "Béni Mellal", "Draa-Tafilalet": "Errachidia",
    "Guelmim-Oued Noun": "Guelmim", "Laayoune-Sakia El Hamra": "Laâyoune",
    "Dakhla-Oued Ed-Dahab": "Dakhla",
}

# Secteurs de la nomenclature CNSS dans Gold -> libellé affiché.
SECTORS = {
    "commerce": "Commerce",
    "industrie manufacturiere": "Industrie manufacturière",
    "construction": "Construction",
    "hebergement et restauration": "Hébergement et restauration",
    "transports et entreposage": "Transports et entreposage",
    "information et communication": "Information et communication",
    "agriculture, sylviculture et peche": "Agriculture, sylviculture et pêche",
    "activites financieres et d'assurance": "Activités financières et d'assurance",
    "services": "Services",
    "autres": "Autres activités",
}

# Niveau de diplôme (catégorie HCP « diplôme et milieu ») -> libellé affiché.
DIPLOMAS = {
    "Sans diplôme": "Sans diplôme",
    "Ayant un diplôme: Niveau moyen": "Diplôme de niveau moyen",
    "Ayant un diplôme: Niveau supérieur": "Diplôme de niveau supérieur",
}
SETTINGS = {"National": "Ensemble du pays", "Urbain": "En ville (urbain)", "Rural": "À la campagne (rural)"}
AGE_GROUPS = {"15 - 24": "15 à 24 ans", "25 - 34": "25 à 34 ans", "35 - 44": "35 à 44 ans",
              "45 et plus": "45 ans et plus"}
SEXES = {"Féminin": "Femme", "Masculin": "Homme"}

CNSS = "CNSS"
CNSS_FIRMS = "CNSS:entreprises_declarantes"
CPI_DOMAIN = "HCP_Inflation"
CPI_MONTHLY = "HCP_Inflation:Indice des prix à la consommation (Mensuel) (Base 100 2017)"
CREDIT = "Financement"
CREDIT_EQUIPMENT = "Financement:credit_objet_terme:Crédits à l'équipement"
CREDIT_TREASURY = "Financement:credit_objet_terme:Comptes débiteurs et crédits de trésorerie"
MICROCREDIT = "Financement:patrimoine_microcredit:Crédits pour la micro-entreprise"
JOBS = "HCP_Chomage"
UNEMP_DIPLOMA = "HCP_Chomage:Taux de chômage selon le diplôme et le milieu (Trimestriel)"
UNEMP_AGE_SETTING = "HCP_Chomage:Taux de chômage selon les tranches d'âge et le milieu (Trimestriel)"
UNEMP_AGE_SEX = "HCP_Chomage:Taux de chômage selon les tranches d'âge et le sexe (Trimestriel)"
UNEMP_DURATION = "HCP_Chomage:Durée de chômage par milieu (Trimestriel)"
EMPLOYMENT_BRANCH = ("HCP_Chomage:Taux d'emploi par branche d'activité de la population active "
                     "occupée (Trimestriel)")

RECENT_QUARTERS = date(2016, 1, 1)
RECENT_MONTHS = date(2023, 1, 1)

PROFILES = {
    "porteur": {
        "label": "Porteur de projet / TPE-PME",
        "pitch": "Vous créez ou développez une activité et voulez situer votre projet dans "
                 "votre région et votre secteur avant de vous lancer.",
        "fields": [
            {"key": "region", "label": "Région du projet", "options": REGIONS},
            {"key": "sector", "label": "Secteur d'activité", "options": SECTORS},
        ],
        "scenario": "simulation",
        "next_actions": [
            "Affiner les hypothèses du simulateur financier avec vos devis et vos prix de vente.",
            "Comparer votre région à une autre région dans le Comparateur.",
            "Ouvrir les sources officielles citées sur data.gov.ma avant de présenter votre dossier.",
        ],
    },
    "diplome": {
        "label": "Jeune diplômé / chercheur d'emploi",
        "pitch": "Vous terminez vos études ou cherchez un emploi et voulez savoir comment le "
                 "chômage touche les personnes de votre profil.",
        "fields": [
            {"key": "diploma", "label": "Niveau de diplôme", "options": DIPLOMAS},
            {"key": "setting", "label": "Où cherchez-vous ?", "options": SETTINGS},
            {"key": "age_group", "label": "Tranche d'âge", "options": AGE_GROUPS},
            {"key": "sex", "label": "Sexe", "options": SEXES},
        ],
        "scenario": "compare_settings",
        "next_actions": [
            "Comparer le chômage de votre niveau de diplôme en ville et à la campagne (étape Scénario).",
            "Suivre la page Chômage & prévision à la prochaine publication trimestrielle du HCP.",
            "Ouvrir les sources officielles citées sur data.gov.ma.",
        ],
    },
}

# --------------------------------------------------------------------------- modèles


class JourneyContext(BaseModel):
    region: str | None = None
    sector: str | None = None
    diploma: str | None = None
    setting: str | None = None
    age_group: str | None = None
    sex: str | None = None


class PlanRequest(BaseModel):
    profile: ProfileId
    context: JourneyContext


class GuidedQuestion(BaseModel):
    id: str
    step: Literal["diagnostic", "questions", "scenario"]
    question: str
    why: str
    limits: list[str]
    request: ExplainChartRequest


class PlanResponse(BaseModel):
    profile: ProfileId
    profile_label: str
    context_labels: dict[str, str]
    questions: list[GuidedQuestion]
    scenario: str
    next_actions: list[str]


class AnsweredQuestion(BaseModel):
    question_id: Annotated[str, Field(min_length=1, max_length=40)]
    result: dict


class SummaryRequest(BaseModel):
    profile: ProfileId
    context: JourneyContext
    answers: Annotated[list[AnsweredQuestion], Field(max_length=20)] = Field(default_factory=list)
    simulation: SimulationResponse | None = None


# --------------------------------------------------------------------------- construction du plan


def _require(context: JourneyContext, key: str, allowed: dict[str, str]) -> str:
    value = getattr(context, key)
    if value not in allowed:
        raise ValueError(f"Valeur inconnue pour {key} : {value!r}.")
    return value


def _series(domain, indicator, label, **filters) -> dict:
    return {"domain": domain, "indicator": indicator, "label": label[:160], **filters}


def _question(qid, step, question, why, limits, title, series, start=None, focus="auto") -> GuidedQuestion:
    request = ExplainChartRequest.model_validate(
        {"title": title[:200], "series": series, "start": start, "focus": focus})
    return GuidedQuestion(id=qid, step=step, question=question, why=why, limits=limits, request=request)


def porteur_plan(context: JourneyContext) -> list[GuidedQuestion]:
    region = _require(context, "region", REGIONS)
    sector = _require(context, "sector", SECTORS)
    region_label, sector_label = REGIONS[region], SECTORS[sector]
    city = REGION_PRICE_CITY[region]
    return [
        _question(
            "porteur-entreprises-region", "diagnostic",
            f"Combien d'entreprises sont déclarées à la CNSS en {region_label} ?",
            "Le nombre d'entreprises déclarantes mesure le tissu économique formel de votre région.",
            ["Deux années disponibles seulement (2021 et 2022).", "Pas de croisement région × secteur."],
            f"Entreprises déclarantes à la CNSS · {region_label}",
            [_series(CNSS, CNSS_FIRMS, f"Entreprises déclarantes · {region_label}", geography=region)],
            focus="tendance"),
        _question(
            "porteur-entreprises-secteur", "diagnostic",
            f"Le secteur « {sector_label} » gagne-t-il des entreprises ?",
            "Un secteur qui attire de nouvelles entreprises signale une demande, mais aussi plus de concurrence.",
            ["Chiffre national : la CNSS ne publie pas le secteur par région.",
             "Deux années disponibles seulement (2021 et 2022)."],
            f"Entreprises déclarantes à la CNSS · {sector_label}",
            [_series(CNSS, CNSS_FIRMS, f"Entreprises déclarantes · {sector_label}", sector=sector)],
            focus="tendance"),
        _question(
            "porteur-prix", "questions",
            f"Les prix augmentent-ils plus vite à {city} qu'au niveau national ?",
            "La hausse des prix pèse sur vos coûts d'achat et sur le pouvoir d'achat de vos clients.",
            ["Indice général des prix à la consommation : il ne mesure pas vos coûts propres.",
             f"{city} est la ville de l'IPC retenue pour la région {region_label}."],
            f"Indice des prix à la consommation · {city} et national (base 100 en 2017)",
            [_series(CPI_DOMAIN, CPI_MONTHLY, f"IPC {city}", category=f"{city} | (GR) GENERAL"),
             _series(CPI_DOMAIN, CPI_MONTHLY, "IPC national", category="National | (GR) GENERAL")],
            start=RECENT_MONTHS, focus="comparaison"),
        _question(
            "porteur-credit", "questions",
            "Le crédit aux entreprises progresse-t-il ?",
            "L'encours de crédit montre si les banques et les associations de microcrédit financent l'activité.",
            ["Encours nationaux en millions de dirhams, pas les taux d'intérêt.",
             "Séries Bank Al-Maghrib arrêtées en 2023 dans les données publiées."],
            "Encours de crédit aux entreprises (millions de DH)",
            [_series(CREDIT, CREDIT_EQUIPMENT, "Crédits à l'équipement", category="Crédits à l'équipement"),
             _series(CREDIT, CREDIT_TREASURY, "Crédits de trésorerie",
                     category="Comptes débiteurs et crédits de trésorerie"),
             _series(CREDIT, MICROCREDIT, "Microcrédit à la micro-entreprise",
                     category="Crédits pour la micro-entreprise")],
            focus="tendance"),
    ]


def diplome_plan(context: JourneyContext) -> list[GuidedQuestion]:
    diploma = _require(context, "diploma", DIPLOMAS)
    setting = _require(context, "setting", SETTINGS)
    age = _require(context, "age_group", AGE_GROUPS)
    sex = _require(context, "sex", SEXES)
    diploma_label, setting_label = DIPLOMAS[diploma], SETTINGS[setting].lower()
    age_label = AGE_GROUPS[age]
    other_sex = "Masculin" if sex == "Féminin" else "Féminin"
    alt_settings = ["Urbain", "Rural"]
    return [
        _question(
            "diplome-niveau", "diagnostic",
            f"Quel est le chômage des personnes « {diploma_label.lower()} » ({setting_label}) ?",
            "Votre niveau de diplôme est le premier facteur qui distingue votre situation de la moyenne.",
            ["Taux trimestriels du HCP, sans détail par filière ni par région."],
            f"Taux de chômage · {diploma_label} et ensemble · {SETTINGS[setting]}",
            [_series(JOBS, UNEMP_DIPLOMA, diploma_label, category=f"{diploma} | {setting}"),
             _series(JOBS, UNEMP_DIPLOMA, "Ensemble des actifs", category=f"Ensemble | {setting}")],
            start=RECENT_QUARTERS, focus="comparaison"),
        _question(
            "diplome-age", "diagnostic",
            f"Et pour les {age_label} ({setting_label}) ?",
            "Le chômage dépend fortement de l'âge, surtout à l'entrée sur le marché du travail.",
            ["Le HCP ne croise pas l'âge et le diplôme dans ces séries."],
            f"Taux de chômage · {age_label} et ensemble · {SETTINGS[setting]}",
            [_series(JOBS, UNEMP_AGE_SETTING, "Votre tranche d'âge", category=f"{age} | {setting}"),
             _series(JOBS, UNEMP_AGE_SETTING, "Tous âges", category=f"Ensemble | {setting}")],
            start=RECENT_QUARTERS, focus="comparaison"),
        _question(
            "diplome-sexe", "questions",
            f"Les femmes et les hommes de {age_label} sont-ils touchés de la même façon ?",
            "L'écart entre femmes et hommes aide à mesurer les obstacles propres à votre profil.",
            ["Chiffres nationaux : le HCP ne croise pas le sexe et le milieu dans cette série."],
            f"Taux de chômage des {age_label} selon le sexe (national)",
            [_series(JOBS, UNEMP_AGE_SEX, f"{SEXES[sex]}s de votre âge", category=f"{age} | {sex}"),
             _series(JOBS, UNEMP_AGE_SEX, f"{SEXES[other_sex]}s de votre âge",
                     category=f"{age} | {other_sex}")],
            start=RECENT_QUARTERS, focus="comparaison"),
        _question(
            "diplome-duree", "questions",
            f"Le chômage dure-t-il longtemps ({setting_label}) ?",
            "La part du chômage de longue durée indique le temps qu'il faut souvent pour retrouver un emploi.",
            ["Répartition des chômeurs selon la durée, tous profils confondus."],
            f"Chômeurs depuis 12 mois et plus · {SETTINGS[setting]} (% des chômeurs)",
            [_series(JOBS, UNEMP_DURATION, "Chômage de longue durée (un an ou plus)",
                     category=f"12 mois et plus | {setting}")],
            start=RECENT_QUARTERS, focus="tendance"),
        _question(
            "diplome-branches", "questions",
            f"Quels grands secteurs emploient ({setting_label}) ?",
            "La part de chaque grand secteur dans l'emploi montre où se trouvent les postes.",
            ["Trois grands secteurs seulement ; pas d'offres d'emploi sur data.gov.ma."],
            f"Répartition de l'emploi par grand secteur · {SETTINGS[setting]} (%)",
            [_series(JOBS, EMPLOYMENT_BRANCH, "Services", category=f"Services | {setting}"),
             _series(JOBS, EMPLOYMENT_BRANCH, "Industrie (y compris bâtiment)",
                     category=f"Industrie (y compris bâtiment) | {setting}"),
             _series(JOBS, EMPLOYMENT_BRANCH, "Agriculture, forêt et pêche",
                     category=f"Agriculture, forêt et pêche | {setting}")],
            start=RECENT_QUARTERS, focus="comparaison"),
        _question(
            "diplome-scenario-milieu", "scenario",
            f"Et si je cherchais en ville plutôt qu'à la campagne, avec un diplôme {diploma_label.lower()} ?",
            "Comparer les milieux aide à choisir où concentrer vos recherches.",
            ["Le milieu de résidence n'est pas le lieu de l'emploi ; pas de détail régional."],
            f"Taux de chômage · {diploma_label} · urbain et rural",
            [_series(JOBS, UNEMP_DIPLOMA, f"{diploma_label} · {SETTINGS[item].split(' (')[0]}",
                     category=f"{diploma} | {item}") for item in alt_settings],
            start=RECENT_QUARTERS, focus="comparaison"),
    ]


PLANNERS = {"porteur": porteur_plan, "diplome": diplome_plan}


def context_labels(profile: str, context: JourneyContext) -> dict[str, str]:
    labels = {}
    for field in PROFILES[profile]["fields"]:
        value = getattr(context, field["key"])
        labels[field["label"]] = field["options"].get(value, value or "—")
    return labels


def build_plan(profile: str, context: JourneyContext) -> PlanResponse:
    if profile not in PLANNERS:
        raise ValueError(f"Profil inconnu : {profile!r}.")
    spec = PROFILES[profile]
    return PlanResponse(profile=profile, profile_label=spec["label"],
                        context_labels=context_labels(profile, context),
                        questions=PLANNERS[profile](context), scenario=spec["scenario"],
                        next_actions=spec["next_actions"])


# --------------------------------------------------------------------------- synthèse


def _fr_number(value) -> str:
    if value is None:
        return "—"
    number = Decimal(str(value))
    text = f"{number:,.2f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.replace(",", " ").replace(".", ",")


def _period(item: dict | None) -> str:
    if not item:
        return ""
    period = str(item.get("period") or item.get("starts_on") or "")
    return period[:10]


def _short_answer(text: str) -> str:
    """First paragraph of the explanation, without its bold heading."""
    for block in (text or "").split("\n\n"):
        cleaned = re.sub(r"^\s*\*\*[^*]{1,40}\*\*\s*:?\s*", "", block).replace("**", "").strip()
        if cleaned:
            return cleaned[:600]
    return ""


def key_figures(result: dict) -> list[dict]:
    figures = []
    for stats in result.get("stats", []):
        last = stats.get("last")
        if not last:
            continue
        change = stats.get("change_over_window") or {}
        unit = stats.get("unit") or ""
        figures.append({
            "series": stats.get("label"),
            "value": last.get("value"), "value_text": _fr_number(last.get("value")),
            "unit": unit, "period": _period(last),
            "first_period": _period(stats.get("first")),
            "absolute_change": change.get("absolute_change"),
            "relative_change_pct": change.get("relative_change_pct"),
        })
    return figures


def _simulation_lines(simulation: SimulationResponse | None) -> list[str]:
    if simulation is None:
        return []
    names = {"unfavorable": "Défavorable", "central": "Central", "favorable": "Favorable"}
    lines = []
    for key in ("unfavorable", "central", "favorable"):
        result = simulation.results.get(key)
        if result is None:
            continue
        payback = f"retour sur trésorerie au mois {_fr_number(result.payback_month)}" \
            if result.payback_month is not None else "pas de retour sur trésorerie sur l'horizon"
        lines.append(f"{names[key]} : résultat d'exploitation {_fr_number(result.operating_result_total)} MAD, "
                     f"trésorerie finale {_fr_number(result.ending_cash)} MAD, {payback}.")
    return lines


def build_summary(request: SummaryRequest) -> dict:
    plan = build_plan(request.profile, request.context)
    questions = {item.id: item for item in plan.questions}
    sections, sources, limits = [], {}, []
    for answer in request.answers:
        question = questions.get(answer.question_id)
        if question is None:
            raise ValueError(f"Question inconnue pour ce profil : {answer.question_id!r}.")
        result = answer.result
        sections.append({"question_id": question.id, "question": question.question,
                         "answer": _short_answer(result.get("answer", "")),
                         "figures": key_figures(result), "provider": result.get("provider")})
        for item in result.get("sources", []):
            if item.get("url"):
                sources.setdefault(item["url"], item.get("label") or item["url"])
        for text in question.limits + list(result.get("warnings", [])):
            if text not in limits:
                limits.append(text)
    simulation = _simulation_lines(request.simulation)
    missing = [item.question for item in plan.questions if item.id not in {a.question_id for a in request.answers}]
    summary = {"profile": plan.profile, "profile_label": plan.profile_label,
               "context": plan.context_labels, "sections": sections, "simulation": simulation,
               "sources": [{"url": url, "label": label} for url, label in sources.items()],
               "limits": limits, "unanswered": missing, "next_actions": plan.next_actions}
    summary["markdown"] = summary_markdown(summary)
    return summary


def summary_markdown(summary: dict) -> str:
    lines = [f"# Synthèse Beyond Numbers · {summary['profile_label']}", ""]
    lines += [f"- **{label}** : {value}" for label, value in summary["context"].items()]
    for section in summary["sections"]:
        lines += ["", f"## {section['question']}", "", section["answer"] or "Pas de réponse.", ""]
        for figure in section["figures"]:
            unit = f" {figure['unit']}" if figure["unit"] else ""
            lines.append(f"- {figure['series']} : {figure['value_text']}{unit} ({figure['period']})")
    if summary["simulation"]:
        lines += ["", "## Rentabilité du projet (vos hypothèses)", ""]
        lines += [f"- {line}" for line in summary["simulation"]]
    if summary["limits"]:
        lines += ["", "## Limites", ""] + [f"- {item}" for item in summary["limits"]]
    lines += ["", "## Et maintenant ?", ""] + [f"- {item}" for item in summary["next_actions"]]
    if summary["sources"]:
        lines += ["", "## Sources (data.gov.ma)", ""]
        lines += [f"- [{item['label']}]({item['url']})" for item in summary["sources"]]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- API


@router.get("/profiles", summary="Profils du parcours et choix proposés")
async def profiles():
    return {"items": [{"id": key, "label": spec["label"], "pitch": spec["pitch"],
                       "fields": [{"key": f["key"], "label": f["label"],
                                   "options": [{"value": v, "label": label} for v, label in f["options"].items()]}
                                  for f in spec["fields"]]}
                      for key, spec in PROFILES.items()]}


@router.post("/plan", response_model=PlanResponse, summary="Questions guidées pour un profil")
async def plan(body: PlanRequest):
    try:
        return build_plan(body.profile, body.context)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.post("/summary", summary="Synthèse du parcours à partir des réponses calculées")
async def summary(body: SummaryRequest):
    try:
        return build_summary(body)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
