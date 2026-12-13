"""Phase 3b : inscription, Autopilot, conformité, applications, mises à jour, filtres."""
import sys
from graph import call
from intune import DM, Template, assign, c, policy, s, target
from lab import check_tenant, ensure, get_all, group_id

check_tenant()
G = {n: group_id(n) for n in ("GRP-U-LAB-Pilote", "GRP-U-LAB-Prod", "GRP-D-AP-All", "GRP-D-APDP-LAB", "GRP-D-Windows-Corp")}
pil, prod, corp = target(G["GRP-U-LAB-Pilote"]), target(G["GRP-U-LAB-Prod"]), target(G["GRP-D-Windows-Corp"])
T = "#microsoft.graph."
echecs = []


def etape(titre):
    """Exécute une étape ; une erreur est signalée sans bloquer les suivantes."""
    def deco(fn):
        print(titre)
        try:
            fn()
        except RuntimeError as e:
            echecs.append(titre)
            print(f"  !  {str(e)[:700]}")
    return deco


@etape("Inscription automatique MDM")
def _():
    p = "/policies/mobileDeviceManagementPolicies/0000000a-0000-0000-c000-000000000000"
    if call("GET", p, beta=True)["appliesTo"] != "all":
        call("PATCH", p, {"appliesTo": "all"}, beta=True)
    print("     portée : tous les utilisateurs")


@etape("Paramètres Entra des appareils (LAPS, admins locaux)")
def _():
    p = "/policies/deviceRegistrationPolicy"
    d = call("GET", p, beta=True)
    d.pop("@odata.context", None)
    d["localAdminPassword"] = {"isEnabled": True}
    d["azureADJoin"]["localAdmins"] = {"enableGlobalAdmins": True, "registeringUsers": {"@odata.type": T + "noDeviceRegistrationMembership"}}
    call("PUT", p, d, beta=True)
    print("     LAPS activé, l'utilisateur qui joint le poste n'est pas admin local")


@etape("Restrictions d'inscription")
def _():
    path = DM + "/deviceEnrollmentConfigurations"
    o, _ = ensure(path, "ENR-Limite-3-Appareils", {"@odata.type": T + "deviceEnrollmentLimitConfiguration", "limit": 3,
                  "description": "3 appareils par utilisateur du lab"}, beta=True)
    assign(path, o["id"], pil, prod, key="enrollmentConfigurationAssignments")
    # Windows personnel reste permis aux pilotes : Autopilot Device Preparation en a besoin
    # tant que les identifiants d'entreprise ne sont pas importés.
    for name, plat, cible in (("ENR-Windows-Perso-Bloque", "windows", [prod]),
                              ("ENR-iOS-Perso-Bloque", "ios", [pil, prod]),
                              ("ENR-Android-Perso-Bloque", "androidForWork", [pil, prod])):
        o, _ = ensure(path, name, {
            "@odata.type": T + "deviceEnrollmentPlatformRestrictionConfiguration", "platformType": plat,
            "description": "Bloque l'inscription des appareils personnels",
            "platformRestriction": {"platformBlocked": False, "personalDeviceEnrollmentBlocked": True}}, beta=True)
        assign(path, o["id"], *cible, key="enrollmentConfigurationAssignments")


@etape("Autopilot")
def _():
    path = DM + "/windowsAutopilotDeploymentProfiles"
    # Intune refuse les tirets dans le nom d'un profil Autopilot (erreur 400 sans détail).
    o, _ = ensure(path, "AP_UserDriven_EntraJoin", {
        "@odata.type": T + "azureADWindowsAutopilotDeploymentProfile", "description": "Autopilot, jonction Entra, utilisateur standard",
        "locale": "fr-FR", "deviceNameTemplate": "LAB-%RAND:6%", "deviceType": "windowsPc",
        "preprovisioningAllowed": True, "hardwareHashExtractionEnabled": True, "roleScopeTagIds": ["0"],
        "outOfBoxExperienceSetting": {"deviceUsageType": "singleUser", "escapeLinkHidden": True, "privacySettingsHidden": True,
                                      "eulaHidden": True, "userType": "standard", "keyboardSelectionPageSkipped": True}}, beta=True)
    if not get_all(f"{path}/{o['id']}/assignments", True):
        call("POST", f"{path}/{o['id']}/assignments", {"target": target(G["GRP-D-AP-All"])}, beta=True)


@etape("Page d'état d'inscription (ESP)")
def _():
    path = DM + "/deviceEnrollmentConfigurations"
    o, _ = ensure(path, "ESP-LAB", {
        "@odata.type": T + "windows10EnrollmentCompletionPageConfiguration", "description": "Bloque le bureau pendant l'installation",
        "showInstallationProgress": True, "blockDeviceSetupRetryByUser": False, "allowDeviceResetOnInstallFailure": True,
        "allowLogCollectionOnInstallFailure": True, "allowDeviceUseOnInstallFailure": False, "installProgressTimeoutInMinutes": 60,
        "customErrorMessage": "Installation interrompue. Contactez le support IT du lab.",
        "trackInstallProgressForAutopilotOnly": True, "disableUserStatusTrackingAfterFirstUser": True,
        "selectedMobileAppIds": []}, beta=True)
    assign(path, o["id"], target(G["GRP-D-AP-All"]), key="enrollmentConfigurationAssignments")


@etape("Autopilot Device Preparation")
def _():
    t, E = Template("80d33118-b7b4-40d8-b15f-81be745e053f_1"), "enrollment_autopilot_dpp_"
    o = policy("APDP-LAB", "Device Preparation : user-driven, jonction Entra, utilisateur standard", [
        c(E + "deploymentmode", "_0"), c(E + "deploymenttype", "_0"), c(E + "jointype", "_0"), c(E + "accountype", "_1"),
        s(E + "timeout", 60), s(E + "customerrormessage", "Contactez le support IT du lab."),
        c(E + "allowskip", "_0"), c(E + "allowdiagnostics", "_1")], tpl=t)
    p = f"{DM}/configurationPolicies/{o['id']}"
    call("POST", p + "/setEnrollmentTimeDeviceMembershipTarget", {"enrollmentTimeDeviceMembershipTargets": [
        {"targetType": "staticSecurityGroup", "targetId": G["GRP-D-APDP-LAB"]}]}, beta=True)
    assign(DM + "/configurationPolicies", o["id"], pil)


@etape("Conformité")
def _():
    path = DM + "/deviceCompliancePolicies"
    o, _ = ensure(path, "WIN-CMP-Base", {
        "@odata.type": T + "windows10CompliancePolicy", "description": "Conformité Windows de base",
        "osMinimumVersion": "10.0.26100.0", "bitLockerEnabled": True, "secureBootEnabled": True, "codeIntegrityEnabled": True,
        "tpmRequired": True, "activeFirewallRequired": True, "antivirusRequired": True, "antiSpywareRequired": True,
        "defenderEnabled": True, "rtpEnabled": True, "signatureOutOfDate": True,
        "passwordRequired": False, "roleScopeTagIds": ["0"],
        "scheduledActionsForRule": [{"ruleName": "PasswordRequired", "scheduledActionConfigurations": [
            {"actionType": "block", "gracePeriodHours": 24, "notificationTemplateId": "", "notificationMessageCCList": []}]}]}, beta=True)
    assign(path, o["id"], corp)


@etape("Appareils sans stratégie = non conformes")
def _():
    call("PATCH", DM, {"settings": {"secureByDefault": True, "deviceComplianceCheckinThresholdDays": 30}}, beta=True)
    print("    ", "secureByDefault =", call("GET", DM + "/settings", beta=True)["secureByDefault"])


@etape("Applications")
def _():
    path = "/deviceAppManagement/mobileApps"
    office, _ = ensure(path, "Microsoft 365 Apps", {
        "@odata.type": T + "officeSuiteApp", "description": "Word, Excel, PowerPoint, Outlook, OneNote et Teams", "publisher": "Microsoft",
        "autoAcceptEula": True, "productIds": ["o365BusinessRetail"], "officePlatformArchitecture": "x64",
        "officeSuiteAppDefaultFileFormat": "officeOpenXMLFormat", "localesToInstall": ["fr-fr"],
        "updateChannel": "monthlyEnterprise", "shouldUninstallOlderVersionsOfOffice": True, "useSharedComputerActivation": False,
        "installProgressDisplayLevel": "none",
        "excludedApps": {"access": True, "bing": True, "excel": False, "groove": True, "infoPath": True, "lync": True, "oneDrive": False,
                         "oneNote": False, "outlook": False, "powerPoint": False, "publisher": True, "sharePointDesigner": True,
                         "teams": False, "visio": True, "word": False}}, beta=True)
    portail, _ = ensure(path, "Portail d'entreprise", {
        "@odata.type": T + "winGetApp", "description": "Company Portal (Microsoft Store)", "publisher": "Microsoft Corporation",
        "packageIdentifier": "9WZDNCRFJ3PZ", "installExperience": {"runAsAccount": "system"}}, beta=True)
    for a in (office, portail):
        st = None if a is office else {"@odata.type": T + "winGetAppAssignmentSettings", "notifications": "showReboot",
                                       "installTimeSettings": None, "restartSettings": None}
        call("POST", f"{path}/{a['id']}/assign", {"mobileAppAssignments": [
            {"@odata.type": T + "mobileAppAssignment", "intent": "required", "target": corp, "settings": st}]}, beta=True)


@etape("Anneaux de mise à jour")
def _():
    path = DM + "/deviceConfigurations"
    for name, q, f, cible in (("WIN-UPD-Ring-Pilote", 0, 0, pil), ("WIN-UPD-Ring-Prod", 7, 0, prod)):
        o, _ = ensure(path, name, {
            "@odata.type": T + "windowsUpdateForBusinessConfiguration", "description": f"Mises à jour qualité différées de {q} jour(s)",
            "qualityUpdatesDeferralPeriodInDays": q, "featureUpdatesDeferralPeriodInDays": f,
            "driversExcluded": False, "microsoftUpdateServiceAllowed": True, "businessReadyUpdatesOnly": "userDefined",
            "automaticUpdateMode": "windowsDefault", "deadlineForQualityUpdatesInDays": 3, "deadlineForFeatureUpdatesInDays": 5,
            "deadlineGracePeriodInDays": 2, "postponeRebootUntilAfterDeadline": True, "userPauseAccess": "disabled",
            "userWindowsUpdateScanAccess": "enabled", "featureUpdatesRollbackWindowInDays": 10}, beta=True)
        assign(path, o["id"], cible)


@etape("Mises à jour de fonctionnalités")
def _():
    path = DM + "/windowsFeatureUpdateProfiles"
    o, _ = ensure(path, "WIN-UPD-Feature-25H2", {"description": "Fixe la version cible à Windows 11 25H2",
                  "featureUpdateVersion": "Windows 11, version 25H2", "roleScopeTagIds": ["0"],
                  "installLatestWindows10OnWindows11IneligibleDevice": False, "installFeatureUpdatesOptional": False}, beta=True)
    assign(path, o["id"], pil, prod)


@etape("Mises à jour qualité (hotpatch)")
def _():
    path = DM + "/windowsQualityUpdatePolicies"
    o, _ = ensure(path, "WIN-UPD-Qualite-Hotpatch", {"description": "Correctifs sans redémarrage quand le poste y est éligible",
                  "hotpatchEnabled": True, "roleScopeTagIds": ["0"]}, beta=True)
    assign(path, o["id"], pil)


@etape("Mises à jour de pilotes")
def _():
    path = DM + "/windowsDriverUpdateProfiles"
    for name, typ, days, cible in (("WIN-UPD-Pilotes-Pilote", "automatic", 0, pil), ("WIN-UPD-Pilotes-Prod", "manual", None, prod)):
        body = {"description": f"Approbation {typ}", "approvalType": typ, "roleScopeTagIds": ["0"]}
        if days is not None:
            body["deploymentDeferralInDays"] = days
        o, _ = ensure(path, name, body, beta=True)
        assign(path, o["id"], cible)


@etape("Filtres")
def _():
    for name, desc, rule in (
            ("FLT-VM", "Machines virtuelles", '(device.model -startsWith "Virtual Machine") or (device.model -contains "VMware") or (device.model -contains "VirtualBox") or (device.model -startsWith "Cloud PC")'),
            ("FLT-Corp", "Appareils d'entreprise", '(device.deviceOwnership -eq "Corporate")')):
        ensure(DM + "/assignmentFilters", name, {"description": desc, "platform": "windows10AndLater", "rule": rule, "roleScopeTags": ["0"]}, beta=True)


@etape("Règle de nettoyage 90 jours")
def _():
    ensure(DM + "/managedDeviceCleanupRules", "Nettoyage-Windows-90j", {"description": "Masque les appareils inactifs depuis 90 jours",
           "deviceCleanupRulePlatformType": "windows", "deviceInactivityBeforeRetirementInDays": 90}, beta=True)


print(f"\n{len(echecs)} étape(s) en erreur : {echecs}" if echecs else "\nToutes les étapes ont réussi.")
sys.exit(bool(echecs))
