"""Relit la configuration dans le tenant et signale ce qui manque ou n'est affecté à personne (lecture seule)."""
import sys
from graph import call
from intune import DM
from lab import check_tenant, get_all

check_tenant()
MAM = "/deviceAppManagement"
noms = {g["id"]: g["displayName"] for g in get_all("/groups?$select=id,displayName&$top=999")}
ATTENDU = {
    DM + "/configurationPolicies": ["WIN-CFG-Base", "WIN-CFG-Edge", "WIN-CFG-OneDrive", "WIN-SEC-HelloForBusiness", "WIN-SEC-LAPS",
        "WIN-SEC-AdminsLocaux", "WIN-SEC-BitLocker", "WIN-SEC-PareFeu", "WIN-SEC-Antivirus", "WIN-SEC-TamperProtection",
        "WIN-SEC-ASR-Audit", "WIN-BL-Windows", "WIN-BL-Edge", "APDP-LAB"],
    DM + "/deviceEnrollmentConfigurations": ["ENR-Limite-3-Appareils", "ENR-Windows-Perso-Bloque", "ENR-iOS-Perso-Bloque",
        "ENR-Android-Perso-Bloque", "ESP-LAB"],
    DM + "/windowsAutopilotDeploymentProfiles": ["AP_UserDriven_EntraJoin"],
    DM + "/deviceCompliancePolicies": ["WIN-CMP-Base", "WIN-CMP-Personnalisee"],
    DM + "/deviceConfigurations": ["WIN-UPD-Ring-Pilote", "WIN-UPD-Ring-Prod"],
    DM + "/windowsFeatureUpdateProfiles": ["WIN-UPD-Feature-25H2"],
    DM + "/windowsQualityUpdatePolicies": ["WIN-UPD-Qualite-Hotpatch"],
    DM + "/windowsDriverUpdateProfiles": ["WIN-UPD-Pilotes-Pilote", "WIN-UPD-Pilotes-Prod"],
    DM + "/deviceManagementScripts": ["WIN-PS-Inventaire", "WIN-PS-Desactiver-SMB1"],
    MAM + "/mobileApps": ["Microsoft 365 Apps", "Portail d'entreprise"],
    MAM + "/iosManagedAppProtections": ["IOS-MAM-Base"], MAM + "/androidManagedAppProtections": ["AND-MAM-Base"],
    MAM + "/targetedManagedAppConfigurations": ["MAM-CFG-Edge", "MAM-CFG-Outlook"],
}
SANS_AFFECTATION = {DM + "/assignmentFilters": ["FLT-VM", "FLT-Corp"], DM + "/managedDeviceCleanupRules": ["Nettoyage-Windows-90j"]}
ko = 0
print("\n| Objet | Affecté à |\n|---|---|")
for path, names in {**ATTENDU, **SANS_AFFECTATION}.items():
    objs = {o.get("displayName") or o.get("name"): o for o in get_all(path, True)}
    for n in names:
        if n not in objs:
            ko += 1
            print(f"| {n} | MANQUANT |")
        elif path in SANS_AFFECTATION:
            print(f"| {n} | (sans objet) |")
        else:
            a = [noms.get(x["target"].get("groupId"), x["target"]["@odata.type"].split(".")[-1])
                 for x in get_all(f"{path}/{objs[n]['id']}/assignments", True)]
            ko += not a
            print(f"| {n} | {', '.join(sorted(a)) or 'PERSONNE'} |")
print("\nAccès conditionnel :")
for p in get_all("/identity/conditionalAccess/policies"):
    print(f"  {p['displayName']} : {p['state']}")
print("MDM :", call("GET", "/policies/mobileDeviceManagementPolicies", beta=True)["value"][0]["appliesTo"],
      "| LAPS :", call("GET", "/policies/deviceRegistrationPolicy", beta=True)["localAdminPassword"]["isEnabled"],
      "| secureByDefault :", call("GET", DM + "/settings", beta=True)["secureByDefault"])
print(f"\n{ko} problème(s)")
sys.exit(bool(ko))
