# Veille alternance cloud / infra (Île-de-France)

Deux scripts Python sans dépendance externe (ils utilisent `curl`).

| Script | Rôle |
|---|---|
| `collect.py` | Collecte les offres sur HelloWork (alternance, Île-de-France), France Travail (recherche « alternance … », Île-de-France) et le site carrière d'AXA |
| `analyze.py` | Classe chaque offre (métier cloud / infra / DevOps, alternance ou non, grand employeur, tier de l'entreprise) et **bloque les offres d'écoles** |

```bash
mkdir -p /tmp/veille
python3 -I tools/veille-alternance/collect.py /tmp/veille
python3 -I tools/veille-alternance/analyze.py /tmp/veille/offers_raw.json /tmp/veille/offers_classified.json
```

Les mots-clés sont dans `HW_KEYWORDS`, `FT_KEYWORDS` et `AXA_KEYWORDS` (`collect.py`). La liste des grands employeurs et leur tier sont dans
`BIG` et `TIER` (`analyze.py`).

## Offres d'écoles bloquées

Les « offres » publiées par des écoles pour recruter des étudiants sont retirées du résultat et de l'affichage.
Une offre est bloquée si :

- le recruteur est une école ou un organisme de formation (liste `SCHOOL_NAMES` : Institut F2I, REDSUP, ISCOD, AURLOM, Studi, CFA…, ou un nom contenant « école », « formation », « academy », « school »…) ;
- le texte parle d'une « entreprise partenaire », de « frais de dossier » ou de « candidature à la formation » (`SCHOOL_PHRASES`) ;
- l'intitulé contient un diplôme : BTS, Bac+X, Mastère, RNCP, Bachelor (`SCHOOL_TITLE`).

Les offres bloquées sont rangées dans `<sortie>_ecoles_bloquees.json` pour vérification.
Pour les garder quand même : `python3 -I tools/veille-alternance/analyze.py <brut.json> <sortie.json> --avec-ecoles`.
