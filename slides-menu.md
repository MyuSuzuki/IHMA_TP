---
marp: true
paginate: true
---

# Marking menu + Bubble Lens

Kurtenbach & Buxton, *The limits of expert performance using hierarchic marking menus*, CHI 1993

- Menu radial hiérarchique : un élément = une **direction**
- **Mode novice** : appuyer et attendre 0,3 s, le menu apparaît autour du point d'appui ; une pause sur un élément « > » ouvre son sous-menu au curseur
- **Mode expert** : tracer la marque sans attendre (ex. haut puis bas = Couleur > Cyan), reconnue au relâchement
- Même geste dans les deux modes : le novice apprend le geste de l'expert

---

# Cohérence avec notre curseur

- **Bubble Cursor** : chaque cible capte toute sa cellule de Voronoï (la cible la plus proche est sélectionnée)
- **Marking menu** : chaque élément capte tout son **secteur angulaire** (la direction la plus proche est sélectionnée), au-delà d'une zone morte de 20 px
- Déclenchement par l'**arrêt du mouvement** dans les deux cas : la lentille s'ouvre en fin de phase corrective, le menu s'affiche après une pause
- Dans la démo, le menu agit sur la bulle captée par le Bubble Lens au moment de l'appui : pas besoin de viser précisément

---

# Points d'implémentation

- `fitts/marking_menu.py`, sans OpenGL (testé dans `test_marking_menu.py`)
- Secteur : `round(atan2(dx, -dy) * n / 2π) % n` (élément 0 en haut, sens horaire)
- Reconnaissance d'une marque : découpage du tracé aux **coins** par Douglas-Peucker (point le plus éloigné du segment début-fin, seuil 25 px, récursif), puis un secteur par segment pour descendre dans la hiérarchie
- Une marque qui s'arrête sur un sous-menu ou trop courte est annulée
- Démo : `python menu_demo.py` (couleur, taille, déplacement, duplication, suppression, annulation)
