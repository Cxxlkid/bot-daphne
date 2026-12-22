"""Découpe les modèles d'interface (assets/templates/*.png) dans des écrans
de référence 1080p, aux positions du catalogue app.vision.templates.T.

À relancer seulement si on change un modèle ou sa position. Les écrans source
viennent des séances enregistrées (dossier captures/, non versionné) ou des
captures de docs/reference-screens.

Usage :
    .venv\\Scripts\\python tools\\make_templates.py [nom_du_modèle …]
"""
from __future__ import annotations

import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

from app.vision.templates import TEMPLATE_DIR, T, roi_at_ref, to_gray  # noqa: E402

S1 = ROOT / "captures/sessions/20261212_165054/screens"
REF = ROOT / "docs/reference-screens"
GC = ROOT / "captures/sessions/20261214_162502/screens"
AL = ROOT / "captures/sessions/20261214_162723/screens"
INV = ROOT / "captures/sessions/20261214_165440/screens"
SNAP = ROOT / "captures/snaps"

SOURCES = {
    "icon_auto_path": S1 / "00014_periodic.jpg",
    "icon_exit": S1 / "00014_periodic.jpg",
    "icon_check": S1 / "00014_periodic.jpg",
    "icon_chest": S1 / "00014_periodic.jpg",
    "battle_spd": S1 / "00009_screen.jpg",
    "battle_auto": S1 / "00009_screen.jpg",
    "chest_open": S1 / "00033_screen.jpg",
    "chest_nothing": S1 / "00033_screen.jpg",
    "who_title": S1 / "00025_screen.jpg",
    "who_close": S1 / "00025_screen.jpg",
    "reward_text": S1 / "00056_screen.jpg",
    "reward_auto": S1 / "00056_screen.jpg",
    "no_treasure": REF / "17_message_no_treasure.webp",
    "dungeon_select": S1 / "00001_periodic.jpg",
    "map_close": ROOT / "captures/watch/2026-12-12_204000/204020_inconnu.jpg",
    "map_floors": ROOT / "captures/watch/2026-12-12_204000/204020_inconnu.jpg",
    "network_error": REF / "50_erreur_reseau_retry_coffre.jpg",
    "network_retry": REF / "50_erreur_reseau_retry_coffre.jpg",
    "defeat_rise": REF / "23_defaite_menu.webp",
    "defeat_accept": REF / "23_defaite_menu.webp",
    "spell_cost": REF / "25_sort_cible_empoisonne.webp",
    "spell_close": REF / "25_sort_cible_empoisonne.webp",
    "sheet_skills": S1 / "00097_screen.jpg",
    "spell_list": S1 / "00097_screen.jpg",
    "latumofis": S1 / "00099_screen.jpg",
    "revive_close": REF / "32_mort_compagnon_vue_large.jpg",
    # Profils (14/12) : Ghost Castle (GC) et Alabaster B1F → B2F (AL).
    "dungeon_ghost": GC / "00002_click.jpg",
    "dungeon_alabaster": AL / "00010_screen.jpg",
    "map_zone3": GC / "00010_screen.jpg",
    "map_zone4": REF / "40_carte_zone4.webp",
    "map_alabaster_b1f": AL / "00038_screen.jpg",
    "map_alabaster_b2f": AL / "00090_screen.jpg",
    "stairs_zone3": GC / "00011_click.jpg",
    "auto_move": GC / "00012_click.jpg",
    "stairs_b1f": AL / "00041_screen.jpg",
    "crystal_return": GC / "00063_screen.jpg",
    "blessing_of": SNAP / "20261215_162054_benediction.png",
    "reinikus": AL / "00112_click.jpg",
    "stone_icon": AL / "00098_screen.jpg",
    "route_not_found": REF / "41_route_introuvable.webp",
    "inv_title": INV / "00008_screen.jpg",
    "item_list_title": INV / "00010_screen.jpg",
    "item_info": INV / "00010_screen.jpg",
    "put_in_storage": INV / "00017_click.jpg",
}


def main() -> None:
    TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[1:])   # noms de modèles à refaire (tous par défaut)
    for name, src in SOURCES.items():
        if only and name not in only:
            continue
        img = cv2.imread(str(src))
        if img is None:
            print(f"!! source introuvable pour {name} : {src}")
            continue
        img = cv2.resize(img, (1920, 1080), interpolation=cv2.INTER_AREA)
        crop = to_gray(roi_at_ref(img, T[name].box))
        cv2.imwrite(str(TEMPLATE_DIR / f"{name}.png"), crop)
        print(f"{name:15s} {crop.shape[1]}×{crop.shape[0]}  <- {src.name}")


if __name__ == "__main__":
    main()
