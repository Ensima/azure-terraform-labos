# Passation – Lab Intune CDX (à coller dans une session Claude locale sur le Mac)

Tu reprends un travail commencé dans une session cloud. Tu tournes sur le Mac d'Ernest.

## Objectif

Créer de A à Z un lab Microsoft Intune / Entra ID sur un tenant de démo, **configuration uniquement** (Ernest ne veut pas de tests sur des postes, pas de VM).

- Plan détaillé : https://claude.ai/artifact/UFUZZ8k8uAuKv4kdEbRAfG
- Dépôt : `ensima/azure-terraform-labos`, branche `claude/ecstatic-brown-sro3e2`, dossier `labs/01-intune-cdx/`
- Script existant : `labs/01-intune-cdx/graph.py` (connexion Microsoft Graph par device code + fonction `call()`)

## Étape 1 – Créer le tenant (avec Claude in Chrome)

1. Ouvrir https://cdx.transform.microsoft.com dans Chrome. Ernest se connecte lui-même avec son compte Numeritek et valide la MFA.
2. Créer un tenant « Microsoft 365 Business Premium Demo – 90 days ».
3. Récupérer le domaine `xxx.onmicrosoft.com`. Le mot de passe admin reste à Ernest : ne jamais le recopier dans le chat ni dans un fichier.
4. Si la page CDX est introuvable ou refuse l'accès : le compte d'Ernest n'a pas les droits partenaire, il doit demander à son collègue.

## Étape 2 – Se connecter à Graph

```bash
pip3 install msal requests
python3 labs/01-intune-cdx/graph.py login xxx.onmicrosoft.com
```

Ernest saisit le code affiché sur https://microsoft.com/devicelogin avec le compte admin du tenant.

## Étape 3 – Configurer (un script par phase dans `labs/01-intune-cdx/`)

Conventions : groupes `GRP-U-*` (utilisateurs) / `GRP-D-*` (appareils), stratégies `WIN-<type>-<sujet>`.

1. **Licences** : inventaire `GET /subscribedSkus`, tableau inclus / non inclus.
2. **Entra ID**
   - Compte d'urgence (break-glass), admin global, exclu de toutes les CA ; Ernest définit son mot de passe.
   - Compte admin Intune distinct ; utilisateurs `lab.pilote1`, `lab.pilote2`, `lab.prod1`, `lab.it1` (service IT / Ventes).
   - Groupes : `GRP-U-LAB-Pilote`, `GRP-U-LAB-Prod`, `GRP-U-Dept-IT` (dynamique `user.department -eq "IT"`), `GRP-U-Licence-BP` (licences par groupe), `GRP-D-AP-All` (`device.devicePhysicalIDs -any (_ -startsWith "[ZTDid]")`), `GRP-D-AP-Tag-LAB` (`device.devicePhysicalIds -any (_ -eq "[OrderID]:LAB")`), `GRP-D-APDP-LAB` (statique, propriétaire : service principal Intune Provisioning Client, AppId `f1346770-5b25-470b-88bd-d5744ab7952c`), `GRP-D-Windows-Corp`.
   - Désactiver les Security Defaults, puis CA en **report-only** : CA001 MFA tous, CA002 MFA admins, CA003 bloquer l'authentification héritée, CA004 appareil conforme (Office 365, Windows), CA005 app protection mobile, CA006 risque de connexion (seulement si licence P2).
3. **Intune socle Windows** : inscription automatique MDM, restrictions de plateforme et de nombre d'appareils (3), profil Autopilot `AP-UserDriven-EntraJoin` (nom `LAB-%RAND:6%`), ESP `ESP-LAB`, politique Autopilot Device Preparation `APDP-LAB`, Settings Catalog `WIN-CFG-Base`, Windows Hello for Business, Edge, OneDrive (silent sign-in + KFM), BitLocker (XTS-AES 256, clé dans Entra, rotation), Windows LAPS, admins locaux, pare-feu, baselines Windows et Edge, conformité `WIN-CMP-Base` + appareils sans stratégie = non conformes, Microsoft 365 Apps, Company Portal (Store), anneaux `WIN-UPD-Ring-Pilote` (0 j) / `WIN-UPD-Ring-Prod` (7 j), stratégies feature / qualité / pilotes, filtres `FLT-VM` et `FLT-Corp`, règle de nettoyage 90 jours.
4. **Avancé** : scripts PowerShell de démo, custom compliance (script + JSON), stratégies Defender (antivirus, ASR en audit, tamper protection). Remediations : nécessitent une licence Windows Enterprise E3/E5, absente de Business Premium.
5. **MAM** : App Protection Policies iOS et Android (Outlook, Teams, Edge), App Configuration Policies.

## Ce qui reste manuel pour Ernest

Connexion CDX et MFA, certificat Apple APNs (Apple ID), liaison Managed Google Play (compte Google), activation du lien Defender ↔ Intune dans le portail Defender.

## Règles

- Ne jamais toucher à un autre tenant que le tenant de démo : vérifier le domaine avant chaque script.
- Aucun mot de passe ni jeton dans le chat ou dans Git.
- Committer les scripts au fur et à mesure sur la branche `claude/ecstatic-brown-sro3e2`.
