"""Page « Mon parcours » : accompagnement guidé selon le profil de l'utilisateur."""

from frontend import journey
from frontend.core import api, safe_api
from frontend.design.components import page_header

journey.journey_page(api, safe_api, page_header)
