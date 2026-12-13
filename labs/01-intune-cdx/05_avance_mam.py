"""Phases 4 et 5 : scripts PowerShell, conformité personnalisée, protection des applications mobiles."""
import base64
import pathlib
from graph import call
from intune import DM, assign, target
from lab import check_tenant, ensure, group_id

check_tenant()
T = "#microsoft.graph."
corp = target(group_id("GRP-D-Windows-Corp"))
users = [target(group_id("GRP-U-LAB-Pilote")), target(group_id("GRP-U-LAB-Prod"))]


def b64(nom):
    return base64.b64encode((pathlib.Path(__file__).parent / "scripts" / nom).read_bytes()).decode()


print("Scripts PowerShell")
for name, f, desc in (("WIN-PS-Inventaire", "inventaire-poste.ps1", "Écrit un inventaire dans C:\\ProgramData\\LAB"),
                      ("WIN-PS-Desactiver-SMB1", "desactiver-smb1.ps1", "Désactive SMBv1")):
    o, _ = ensure(DM + "/deviceManagementScripts", name, {
        "description": desc, "scriptContent": b64(f), "fileName": f, "runAsAccount": "system",
        "enforceSignatureCheck": False, "runAs32Bit": False, "roleScopeTagIds": ["0"]}, beta=True)
    assign(DM + "/deviceManagementScripts", o["id"], corp, key="deviceManagementScriptAssignments")

print("Conformité personnalisée")
sc, _ = ensure(DM + "/deviceComplianceScripts", "WIN-CMP-Detection", {
    "description": "Espace disque et Windows Update", "publisher": "LAB", "detectionScriptContent": b64("conformite-detection.ps1"),
    "runAsAccount": "system", "enforceSignatureCheck": False, "runAs32Bit": False, "roleScopeTagIds": ["0"]}, beta=True)
o, _ = ensure(DM + "/deviceCompliancePolicies", "WIN-CMP-Personnalisee", {
    "@odata.type": T + "windows10CompliancePolicy", "description": "Conformité par script (espace disque, Windows Update)",
    "roleScopeTagIds": ["0"],
    "deviceCompliancePolicyScript": {"deviceComplianceScriptId": sc["id"], "rulesContent": b64("conformite-regles.json")},
    "scheduledActionsForRule": [{"ruleName": "PasswordRequired", "scheduledActionConfigurations": [
        {"actionType": "block", "gracePeriodHours": 72, "notificationTemplateId": "", "notificationMessageCCList": []}]}]}, beta=True)
assign(DM + "/deviceCompliancePolicies", o["id"], corp)

print("Protection des applications mobiles (MAM)")
MAM = "/deviceAppManagement"
IOS = ["com.microsoft.Office.Outlook", "com.microsoft.skype.teams", "com.microsoft.msedge"]
AND = ["com.microsoft.office.outlook", "com.microsoft.teams", "com.microsoft.emmx"]
ios_apps = [{"mobileAppIdentifier": {"@odata.type": T + "iosMobileAppIdentifier", "bundleId": b}} for b in IOS]
and_apps = [{"mobileAppIdentifier": {"@odata.type": T + "androidMobileAppIdentifier", "packageId": b}} for b in AND]
commun = {
    "periodOfflineBeforeAccessCheck": "PT12H", "periodOnlineBeforeAccessCheck": "PT30M", "periodOfflineBeforeWipeIsEnforced": "P90D",
    "allowedInboundDataTransferSources": "allApps", "allowedOutboundDataTransferDestinations": "managedApps",
    "allowedOutboundClipboardSharingLevel": "managedAppsWithPasteIn", "organizationalCredentialsRequired": False,
    "dataBackupBlocked": True, "deviceComplianceRequired": True, "saveAsBlocked": True, "managedBrowser": "microsoftEdge",
    "managedBrowserToOpenLinksRequired": True, "allowedDataStorageLocations": ["oneDriveForBusiness", "sharePoint"],
    "pinRequired": True, "pinCharacterSet": "numeric", "minimumPinLength": 6, "simplePinBlocked": True, "maximumPinRetries": 5,
    "printBlocked": True, "contactSyncBlocked": False, "fingerprintBlocked": False, "roleScopeTagIds": ["0"]}
for name, seg, apps, plus in (
        ("IOS-MAM-Base", "iosManagedAppProtections", ios_apps, {"appDataEncryptionType": "whenDeviceLocked", "faceIdBlocked": False, "minimumRequiredOsVersion": "17.0"}),
        ("AND-MAM-Base", "androidManagedAppProtections", and_apps, {"encryptAppData": True, "screenCaptureBlocked": True, "minimumRequiredOsVersion": "13.0"})):
    o, _ = ensure(f"{MAM}/{seg}", name, {"@odata.type": f"{T}{seg[:-1]}", "description": "Outlook, Teams et Edge", **commun, **plus}, beta=True)
    call("POST", f"{MAM}/{seg}/{o['id']}/targetApps", {"appGroupType": "selectedPublicApps", "apps": apps}, beta=True)
    assign(f"{MAM}/{seg}", o["id"], *users)

print("Configuration des applications")
for name, desc, ids, conf in (
        ("MAM-CFG-Edge", "Page d'accueil et SmartScreen dans Edge mobile", ("com.microsoft.msedge", "com.microsoft.emmx"),
         {"com.microsoft.intune.mam.managedbrowser.homepage": "https://www.office.com",
          "com.microsoft.intune.mam.managedbrowser.SmartScreenEnabled": "true"}),
        ("MAM-CFG-Outlook", "Boîte prioritaire désactivée, signature par défaut désactivée", ("com.microsoft.Office.Outlook", "com.microsoft.office.outlook"),
         {"com.microsoft.outlook.Mail.FocusedInbox": "false", "com.microsoft.outlook.Mail.DefaultSignatureEnabled": "false"})):
    path = MAM + "/targetedManagedAppConfigurations"
    o, _ = ensure(path, name, {"description": desc, "customSettings": [{"name": k, "value": v} for k, v in conf.items()],
                               "roleScopeTagIds": ["0"]}, beta=True)
    call("POST", f"{path}/{o['id']}/targetApps", {"appGroupType": "selectedPublicApps", "apps": [
        {"mobileAppIdentifier": {"@odata.type": T + "iosMobileAppIdentifier", "bundleId": ids[0]}},
        {"mobileAppIdentifier": {"@odata.type": T + "androidMobileAppIdentifier", "packageId": ids[1]}}]}, beta=True)
    assign(path, o["id"], *users)
print("Terminé.")
