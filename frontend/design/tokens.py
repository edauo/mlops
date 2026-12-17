"""Design tokens de Beyond Numbers : la seule source des couleurs, tailles et espacements.

Aucune page ne doit écrire de code hexadécimal : elle passe par ces constantes
(ou par les composants de ``frontend.design.components``).
"""

from __future__ import annotations

# --------------------------------------------------------------------------- couleurs d'interface
INK = "#17324a"        # texte principal, titres
MUTED = "#4d6370"      # texte secondaire, légendes
ACCENT = "#2f6f74"     # couleur de marque : actions, sélection
CANVAS = "#f5f7f6"     # fond de l'application
SURFACE = "#ffffff"    # cartes, panneaux, graphiques
LINE = "#dfe7e4"       # bordures, séparateurs
GOOD = "#23704b"       # statut favorable (toujours avec ▲/▼ et un libellé)
BAD = "#a5321f"        # statut défavorable (toujours avec ▲/▼ et un libellé)

# Nuances dérivées (états, fonds doux). Même famille que les couleurs ci-dessus.
ACCENT_STRONG = "#24595d"   # survol des boutons
ACCENT_SOFT = "#e6f0ee"     # fond d'élément sélectionné
ACCENT_RING = "rgba(47, 111, 116, .35)"
FIELD_BORDER = "#cfdbd8"
HOVER = "#f1f5f4"
SUBTLE = "#f3f6f5"          # bloc d'état de la barre latérale
NAV_TEXT = "#3c5260"
GRID = "#e8eeec"            # quadrillage des graphiques
GOOD_SOFT = "#e3f2ea"
BAD_SOFT = "#fbe9e7"
WARN = "#9a6412"            # statut « attention » (texte lisible sur fond clair)
WARN_SOFT = "#fbf3ea"
WARN_INK = "#7a4313"
HEADER_GLASS = "rgba(245, 247, 246, .85)"

STATUS = {"ok": GOOD, "warn": WARN, "down": BAD}

# --------------------------------------------------------------------------- palettes de données
# Catégorielle : identité des séries, ordre fixe (jamais recyclé). Validée par le script
# dataviz (bande de luminance, chroma ≥ 0,1, séparation CVD ΔE ≥ 12, contraste ≥ 3:1 sur blanc).
CATEGORICAL = ["#00929c", "#d65a22", "#2d62b0", "#478a2e", "#9b47a3", "#a8770a"]
# Séquentielle : une seule teinte (celle de la marque), du clair au foncé, pour les grandeurs.
SEQUENTIAL = ["#e3f0f0", "#b5d6d7", "#7fb5b8", "#4a9195", "#2f6f74", "#1d4a4e"]
# Divergente : deux pôles + un milieu gris neutre, pour les écarts à une référence.
DIVERGING = ["#b4501f", "#e3a27f", "#e6e9e8", "#7fb0c2", "#2d62a0"]
OBSERVED = INK                 # série observée unique
PROJECTION = CATEGORICAL[1]    # projection / prévision (pointillé)
HIGHLIGHT_BAND = "#eef3f2"     # zone de période mise en évidence

# --------------------------------------------------------------------------- typographie (px)
FONT_XS = 12   # plancher : aucun texte en dessous
FONT_SM = 14
FONT_MD = 16
FONT_LG = 20
FONT_XL = 28
FONT_SIZES = (FONT_XS, FONT_SM, FONT_MD, FONT_LG, FONT_XL)

# --------------------------------------------------------------------------- espacements et rayons (px)
SPACE_1, SPACE_2, SPACE_3, SPACE_4, SPACE_5, SPACE_6 = 4, 8, 12, 16, 24, 32
SPACING = (SPACE_1, SPACE_2, SPACE_3, SPACE_4, SPACE_5, SPACE_6)
RADIUS_SM, RADIUS_MD, RADIUS_LG = 8, 12, 16
RADII = (RADIUS_SM, RADIUS_MD, RADIUS_LG)


def px(value: int) -> str:
    return f"{value}px"
