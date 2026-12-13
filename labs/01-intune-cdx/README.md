# Lab 01 – Intune et Entra ID sur un tenant de démo CDX

Configuration complète d'un tenant Microsoft 365 Business Premium de démo (90 jours) avec Microsoft Graph.
Configuration uniquement : aucun poste n'est inscrit.

## Lancer le lab

```bash
python3 -m venv ~/.venvs/lab-intune && ~/.venvs/lab-intune/bin/pip install msal requests
```

Puis, avec `~/.venvs/lab-intune/bin/python`, dans l'ordre :

| Script | Rôle |
|---|---|
| `graph.py login <domaine>.onmicrosoft.com` | Connexion par code, avec le compte admin du tenant |
| `01_licences.py` | Inventaire des licences (lecture seule) |
| `02_entra.py` | Comptes, groupes, rôles, accès conditionnel en report-only |
| `03_intune_strategies.py` | Settings Catalog, sécurité du poste, baselines |
| `04_intune_socle.py` | Inscription, Autopilot, conformité, applications, mises à jour, filtres |
| `05_avance_mam.py` | Scripts PowerShell, conformité personnalisée, protection des applications mobiles |
| `99_verification.py` | Relit tout dans le tenant (lecture seule) |

Les scripts se relancent sans créer de doublons, mais ne modifient pas un objet existant. `lab.py` refuse
tout domaine qui ne ressemble pas à un tenant CDX. Le jeton est stocké hors du dépôt (`~/.lab_intune_token.json`).

## Choix à connaître

- **Accès conditionnel** : CA001 à CA006 sont en report-only et n'appliquent rien. Le tenant contient aussi une
  règle MFA active posée par Microsoft pour les partenaires : les scripts n'y touchent pas.
- **Compte d'urgence** : `bg.urgence` est exclu de CA001 à CA006, mais pas de la règle MFA de Microsoft.
- **Mots de passe** : aléatoires et jamais affichés. Les réinitialiser dans le centre d'administration Entra.
- **Licences** : 24 des 25 licences sont prises par les utilisateurs de démo, seul `lab.pilote1` est dans `GRP-U-Licence-BP`.
- **Baselines** : les réglages gérés par une stratégie dédiée (BitLocker, pare-feu, LAPS, ASR…) en sont retirés.
- **Windows personnel** : bloqué pour Prod, permis aux pilotes, car Autopilot Device Preparation en a besoin sans
  identifiants d'entreprise importés.
- **Nom du profil Autopilot** : `AP_UserDriven_EntraJoin`, Intune a refusé la version avec des tirets.
- **Remediations** : non configurées, elles demandent Windows Enterprise E3/E5.

## Étapes manuelles

1. Réinitialiser les mots de passe de `bg.urgence` et `adm.intune`, puis enregistrer leur MFA.
2. Certificat Apple APNs (Apple ID).
3. Liaison Managed Google Play (compte Google).
4. Lien Defender ↔ Intune dans le portail Defender, nécessaire à `WIN-SEC-TamperProtection`.
