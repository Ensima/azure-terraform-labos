"""Phase 2 : comptes, groupes, rôles et accès conditionnel (report-only)."""
from graph import call
from lab import SKU_BP, check_tenant, ensure, get_all, random_password, retry

ROLE_GA = "62e90394-69f5-4237-9190-012177145e10"
ROLE_INTUNE = "3a2c62db-5318-420d-8d74-23affee5d9d5"
APDP_APPID = "f1346770-5b25-470b-88bd-d5744ab7952c"  # Intune Provisioning Client
domain = check_tenant()

print("Utilisateurs (mots de passe aléatoires, à réinitialiser dans le portail)")
USERS = {  # alias: (nom affiché, service, rôle)
    "bg.urgence": ("Compte d'urgence (break-glass)", None, ROLE_GA),
    "adm.intune": ("Admin Intune", "IT", ROLE_INTUNE),
    "lab.pilote1": ("Lab Pilote 1", "IT", None),
    "lab.pilote2": ("Lab Pilote 2", "Ventes", None),
    "lab.prod1": ("Lab Prod 1", "Ventes", None),
    "lab.it1": ("Lab IT 1", "IT", None),
}
uid = {}
for alias, (nom, service, role) in USERS.items():
    body = {"displayName": nom, "accountEnabled": True, "mailNickname": alias, "usageLocation": "FR",
            "passwordProfile": {"password": random_password(), "forceChangePasswordNextSignIn": alias != "bg.urgence"}}
    if service:
        body["department"] = service
    u, _ = ensure("/users", f"{alias}@{domain}", body, key="userPrincipalName")
    uid[alias] = u["id"]

print("Rôles")
existing = {(r["principalId"], r["roleDefinitionId"]) for r in get_all("/roleManagement/directory/roleAssignments")}
for alias, (_, _, role) in USERS.items():
    if role and (uid[alias], role) not in existing:
        retry(lambda: call("POST", "/roleManagement/directory/roleAssignments",
                           {"principalId": uid[alias], "roleDefinitionId": role, "directoryScopeId": "/"}))
        print(f"  +  rôle pour {alias}")

print("Groupes")
DYN = {
    "GRP-U-Dept-IT": ("Utilisateurs du service IT", '(user.department -eq "IT")'),
    "GRP-D-AP-All": ("Tous les appareils Autopilot", '(device.devicePhysicalIDs -any (_ -startsWith "[ZTDid]"))'),
    "GRP-D-AP-Tag-LAB": ("Appareils Autopilot avec le tag LAB", '(device.devicePhysicalIds -any (_ -eq "[OrderID]:LAB"))'),
    "GRP-D-Windows-Corp": ("Appareils Windows d'entreprise", '(device.deviceOSType -eq "Windows") and (device.deviceOwnership -eq "Company")'),
}
STATIC = {
    "GRP-U-LAB-Pilote": ("Utilisateurs pilotes", ["lab.pilote1", "lab.pilote2", "lab.it1"]),
    "GRP-U-LAB-Prod": ("Utilisateurs de production", ["lab.prod1"]),
    # Une seule licence Business Premium est libre dans le tenant CDX : un seul membre.
    "GRP-U-Licence-BP": ("Licence Business Premium par groupe", ["lab.pilote1"]),
    "GRP-D-APDP-LAB": ("Appareils Autopilot Device Preparation", []),
}
base = {"mailEnabled": False, "securityEnabled": True}
for name, (desc, rule) in DYN.items():
    ensure("/groups", name, {**base, "mailNickname": name, "description": desc, "groupTypes": ["DynamicMembership"],
                             "membershipRule": rule, "membershipRuleProcessingState": "On"})
gid = {}
for name, (desc, members) in STATIC.items():
    g, _ = ensure("/groups", name, {**base, "mailNickname": name, "description": desc})
    gid[name] = g["id"]
    have = {m["id"] for m in retry(lambda: get_all(f"/groups/{g['id']}/members?$select=id"))}
    for alias in members:
        if uid[alias] not in have:
            retry(lambda: call("POST", f"/groups/{g['id']}/members/$ref",
                               {"@odata.id": f"https://graph.microsoft.com/v1.0/directoryObjects/{uid[alias]}"}))

print("Propriétaire de GRP-D-APDP-LAB : Intune Provisioning Client")
sp = get_all(f"/servicePrincipals?$filter=appId eq '{APDP_APPID}'")
sp = sp[0] if sp else call("POST", "/servicePrincipals", {"appId": APDP_APPID})
g = gid["GRP-D-APDP-LAB"]
if sp["id"] not in {o["id"] for o in get_all(f"/groups/{g}/owners", beta=True)}:
    retry(lambda: call("POST", f"/groups/{g}/owners/$ref",
                       {"@odata.id": f"https://graph.microsoft.com/v1.0/directoryObjects/{sp['id']}"}))

print("Licence par groupe")
g = gid["GRP-U-Licence-BP"]
if not call("GET", f"/groups/{g}?$select=assignedLicenses")["assignedLicenses"]:
    retry(lambda: call("POST", f"/groups/{g}/assignLicense",
                       {"addLicenses": [{"skuId": SKU_BP, "disabledPlans": []}], "removeLicenses": []}))

print("Security Defaults")
sd = "/policies/identitySecurityDefaultsEnforcementPolicy"
if call("GET", sd)["isEnabled"]:
    call("PATCH", sd, {"isEnabled": False})
print("  désactivés (requis pour l'accès conditionnel)")

print("Accès conditionnel (report-only)")
ADMIN_ROLES = [ROLE_GA, ROLE_INTUNE,
               "194ae4cb-b126-40b2-bd5b-6091b380977d",  # Security Administrator
               "b1be1c3e-b65d-4f19-8427-f6fa0d97feb9",  # Conditional Access Administrator
               "fe930be7-5e62-47db-91af-98c3a49a38b1",  # User Administrator
               "729827e3-9c14-49f7-bb1b-9608f156bbb8",  # Helpdesk Administrator
               "29232cdf-9323-42fd-ade2-1d097af3e4de",  # Exchange Administrator
               "f28a1f50-f6e7-4571-818b-6a12f2af6b6c",  # SharePoint Administrator
               "e8611ab8-c189-46e8-94e1-60213ab1f814",  # Privileged Role Administrator
               "c4e39bd9-1100-46d3-8c65-fb160da0071f",  # Authentication Administrator
               "b0f54661-2d74-4c50-afa3-1ec803f12efe"]  # Billing Administrator
bg = [uid["bg.urgence"]]
tous = {"includeUsers": ["All"], "excludeUsers": bg}


def ca(name, control, apps="All", users=None, clients=("all",), **cond):
    ensure("/identity/conditionalAccess/policies", name, {
        "state": "enabledForReportingButNotEnforced",
        "conditions": {"users": users or tous, "applications": {"includeApplications": [apps]},
                       "clientAppTypes": list(clients), **cond},
        "grantControls": {"operator": "OR", "builtInControls": [control]}})


ca("CA001-MFA-Tous", "mfa")
ca("CA002-MFA-Admins", "mfa", users={"includeRoles": ADMIN_ROLES, "excludeUsers": bg})
ca("CA003-Bloquer-Auth-Heritee", "block", clients=("exchangeActiveSync", "other"))
ca("CA004-Appareil-Conforme-Windows", "compliantDevice", apps="Office365", platforms={"includePlatforms": ["windows"]})
ca("CA005-App-Protection-Mobile", "compliantApplication", apps="Office365", platforms={"includePlatforms": ["android", "iOS"]})
if any(p["servicePlanName"] == "AAD_PREMIUM_P2" for s in get_all("/subscribedSkus") for p in s["servicePlans"]):
    ca("CA006-Risque-Connexion", "mfa", signInRiskLevels=["medium", "high"])
else:
    print("  -  CA006 ignorée : pas de licence Entra ID P2")
