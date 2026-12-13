"""Phase 3a : stratégies Windows (Settings Catalog, sécurité du point de terminaison, baselines)."""
from graph import call
from intune import Template, c, cl, defaults, g, policy, s, sl, target
from lab import check_tenant, ensure, get_all, group_id, retry

domain = check_tenant()
tenant = call("GET", "/organization")["value"][0]["id"]
corp = target(group_id("GRP-D-Windows-Corp"))
pilote = target(group_id("GRP-U-LAB-Pilote"))
P = "device_vendor_msft_policy_config_"
roots = set()  # réglages gérés par une stratégie dédiée, retirés des baselines


def pol(name, desc, settings, *targets, tpl=None):
    roots.update(x[1] for x in settings)
    return policy(name, desc, settings, *targets, tpl=tpl)


print("Settings Catalog")
pol("WIN-CFG-Base", "Réglages Windows de base", [
    c(P + "system_allowtelemetry", "_1"),
    s(P + "localpoliciessecurityoptions_interactivelogon_machineinactivitylimit_v2", 900),
    s(P + "timelanguagesettings_configuretimezone", "Romance Standard Time"),
    c(P + "smartscreen_enablesmartscreeninshell", "_1"),
    c(P + "smartscreen_preventoverrideforfilesinshell", "_1"),
    c(P + "autoplay_disallowautoplayfornonvolumedevices", "_1"),
    c(P + "newsandinterests_allownewsandinterests", "_0"),
    c(P + "experience_allowcortana", "_0"),
    c(P + "deliveryoptimization_dodownloadmode", "_1"),
], corp)

E1 = P + "microsoft_edge~policy~microsoft_edge"
pol("WIN-CFG-Edge", "Microsoft Edge", [
    c(E1 + "~startup_homepagelocation", "_1", s(E1 + "~startup_homepagelocation_homepagelocation", "https://www.office.com")),
    c(P + "microsoft_edgev80diff~policy~microsoft_edge_hidefirstrunexperience", "_1"),
    c(E1 + "_browsersignin", "_1", c(E1 + "_browsersignin_browsersignin", "_1")),
    c(E1 + "~passwordmanager_passwordmanagerenabled", "_0"),
    c(E1 + "~smartscreen_smartscreenenabled", "_1"),
    c(P + "microsoft_edgev80diff~policy~microsoft_edge~smartscreen_smartscreenpuaenabled", "_1"),
], corp)

O = P + "onedrivengscv2~policy~onedrivengsc_"
K = O + "kfmoptinnowizard"
pol("WIN-CFG-OneDrive", "Connexion silencieuse et redirection des dossiers connus (KFM)", [
    c(O + "silentaccountconfig", "_1"),
    c(O + "filesondemandenabled", "_1"),
    c(O + "kfmblockoptout", "_1"),
    c(K, "_1", s(K + "_kfmoptinnowizard_textbox", tenant), c(K + "_kfmoptinnowizard_dropdown", "_1")),
], corp)

print("Protection des comptes")
H = "device_vendor_msft_passportforwork_{tenantid}"
pol("WIN-SEC-HelloForBusiness", "Windows Hello for Business et Credential Guard", [
    c(P + "deviceguard_lsacfgflags", "_2"),
    g(H, [c(H + "_policies_usepassportforwork", "_true"), c(H + "_policies_requiresecuritydevice", "_true"),
          s(H + "_policies_pincomplexity_minimumpinlength", 6), c(H + "_policies_enablepinrecovery", "_true")]),
], corp, tpl=Template("fcef01f2-439d-4c3f-9184-823fd6e97646_1"))

L = "device_vendor_msft_laps_policies_"
pol("WIN-SEC-LAPS", "Windows LAPS, mot de passe sauvegardé dans Entra ID", [
    c(L + "backupdirectory", "_1", s(L + "passwordagedays_aad", 30)),
    c(L + "passwordcomplexity", "_4"),
    s(L + "passwordlength", 16),
    c(L + "postauthenticationactions", "_3"),
    s(L + "postauthenticationresetdelay", 8),
], corp, tpl=Template("adc46e5a-f4aa-4ff6-aeff-4f27bc525796_1"))

grp, _ = ensure("/groups", "GRP-U-LAB-AdminsLocaux", {
    "mailEnabled": False, "securityEnabled": True, "mailNickname": "GRP-U-LAB-AdminsLocaux",
    "description": "Administrateurs locaux des postes Windows du lab"})
it1 = call("GET", f"/users/lab.it1@{domain}?$select=id")["id"]
if it1 not in {m["id"] for m in retry(lambda: get_all(f"/groups/{grp['id']}/members?$select=id"))}:
    retry(lambda: call("POST", f"/groups/{grp['id']}/members/$ref",
                       {"@odata.id": f"https://graph.microsoft.com/v1.0/directoryObjects/{it1}"}))
A = P + "localusersandgroups_configure"
G = A + "_groupconfiguration_accessgroup"
pol("WIN-SEC-AdminsLocaux", "Ajoute GRP-U-LAB-AdminsLocaux aux administrateurs locaux", [
    g(A, [g(G, [cl(G + "_desc", "_administrators"), c(G + "_action", "_add_update"),
                c(G + "_userselectiontype", "_users", sl(G + "_users", grp["securityIdentifier"]))])]),
], corp, tpl=Template("22968f54-45fa-486c-848e-f8224aa69772_1"))

print("BitLocker et pare-feu")
B = "device_vendor_msft_bitlocker_"
M, R, F = B + "encryptionmethodbydrivetype", B + "systemdrivesrecoveryoptions", B + "fixeddrivesrecoveryoptions"
pol("WIN-SEC-BitLocker", "XTS-AES 256, chiffrement silencieux, clé de récupération dans Entra ID et rotation", [
    c(B + "requiredeviceencryption", "_1"),
    c(B + "allowwarningforotherdiskencryption", "_0", c(B + "allowstandarduserencryption", "_1")),
    c(B + "configurerecoverypasswordrotation", "_1"),
    c(M, "_1", c(M + "_encryptionmethodwithxtsosdropdown_name", "_7"), c(M + "_encryptionmethodwithxtsfdvdropdown_name", "_7"),
      c(M + "_encryptionmethodwithxtsrdvdropdown_name", "_7")),
    c(R, "_1", c(R + "_osrequireactivedirectorybackup_name", "_1"), c(R + "_osactivedirectorybackup_name", "_1"),
      c(R + "_osrecoverypasswordusagedropdown_name", "_2"), c(R + "_osrecoverykeyusagedropdown_name", "_2"),
      c(R + "_oshiderecoverypage_name", "_1"), c(R + "_osallowdra_name", "_0"),
      c(R + "_osactivedirectorybackupdropdown_name", "_1")),
    c(F, "_1", c(F + "_fdvrequireactivedirectorybackup_name", "_1"), c(F + "_fdvactivedirectorybackup_name", "_1"),
      c(F + "_fdvrecoverypasswordusagedropdown_name", "_2"), c(F + "_fdvrecoverykeyusagedropdown_name", "_2"),
      c(F + "_fdvhiderecoverypage_name", "_1"), c(F + "_fdvallowdra_name", "_0"),
      c(F + "_fdvactivedirectorybackupdropdown_name", "_1")),
], corp, tpl=Template("46ddfc50-d10f-4867-b852-9434254b3bff_1"))

W = "vendor_msft_firewall_mdmstore_"
pol("WIN-SEC-PareFeu", "Pare-feu actif sur les trois profils, connexions entrantes bloquées par défaut", [
    c(f"{W}{p}profile_enablefirewall", "_true", c(f"{W}{p}profile_defaultinboundaction", "_1"),
      c(f"{W}{p}profile_defaultoutboundaction", "_0"), c(f"{W}{p}profile_enablelogdroppedpackets", "_true"))
    for p in ("domain", "private", "public")
], corp, tpl=Template("6078910e-d808-4a9f-a51d-1b8a7bacb7c0_1"))

print("Defender")
D = P + "defender_"
pol("WIN-SEC-Antivirus", "Microsoft Defender Antivirus", [
    c(D + "allowrealtimemonitoring", "_1"), c(D + "allowbehaviormonitoring", "_1"), c(D + "allowioavprotection", "_1"),
    c(D + "allowcloudprotection", "_1"), c(D + "cloudblocklevel", "_2"), s(D + "cloudextendedtimeout", 50),
    c(D + "submitsamplesconsent", "_1"), c(D + "puaprotection", "_1"), c(D + "enablenetworkprotection", "_2"),
    c(D + "checkforsignaturesbeforerunningscan", "_1"),
], corp, tpl=Template("804339ad-1553-4478-a742-138fb5807418_1"))
pol("WIN-SEC-TamperProtection", "Protection contre les falsifications (nécessite le lien Defender - Intune)", [
    c("vendor_msft_defender_configuration_tamperprotection_options", "_0"),
], corp, tpl=Template("d948ff9b-99cb-4ee0-8012-1fbc09685377_1"))
asr = Template("e8c053d6-9f95-42b1-a7f1-ebfd71c67a4b_1")
R0 = D + "attacksurfacereductionrules"
rules = sorted(i for i in asr.idx if i.startswith(R0 + "_") and not i.endswith("_perruleexclusions"))
pol("WIN-SEC-ASR-Audit", "Toutes les règles ASR en audit", [g(R0, [c(i, "_audit") for i in rules])], corp, tpl=asr)
print(f"     {len(rules)} règles ASR en audit")

print("Baselines (sans les réglages des stratégies dédiées)")
for name, tid in (("WIN-BL-Windows", "66df8dce-0166-4b82-92f7-1f74e3ca17a3_6"), ("WIN-BL-Edge", "c66347b7-8325-4954-a235-3bf2233dfbfd_4")):
    t = Template(tid)
    al = [x for x in (defaults(n) for n in t.items) if x]
    keep = [x for x in al if x[1] not in roots]
    policy(name, f"{t.meta['displayName']} {t.meta['displayVersion']}", keep, pilote, tpl=t)
    print(f"     {len(keep)} réglages gardés, {len(al) - len(keep)} laissés aux stratégies dédiées")
