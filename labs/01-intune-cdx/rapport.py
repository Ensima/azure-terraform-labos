"""Génère un rapport HTML daté à partir de l'état réel du tenant (lecture seule)."""
import datetime
import html
import sys
from graph import call
from intune import DM
from lab import check_tenant, get_all

domain = check_tenant()
MAM = "/deviceAppManagement"
noms = {g["id"]: g["displayName"] for g in get_all("/groups?$select=id,displayName&$top=999")}
PREFIXES = ("WIN-", "ENR-", "ESP-LAB", "APDP-", "AP_", "IOS-MAM", "AND-MAM", "MAM-CFG", "Microsoft 365 Apps", "Portail d'entreprise")
SECTIONS = (
    ("Stratégies de configuration et de sécurité", DM + "/configurationPolicies"),
    ("Conformité", DM + "/deviceCompliancePolicies"),
    ("Restrictions d'inscription et ESP", DM + "/deviceEnrollmentConfigurations"),
    ("Windows Autopilot", DM + "/windowsAutopilotDeploymentProfiles"),
    ("Anneaux de mise à jour", DM + "/deviceConfigurations"),
    ("Mises à jour de fonctionnalités", DM + "/windowsFeatureUpdateProfiles"),
    ("Mises à jour qualité", DM + "/windowsQualityUpdatePolicies"),
    ("Mises à jour de pilotes", DM + "/windowsDriverUpdateProfiles"),
    ("Scripts PowerShell", DM + "/deviceManagementScripts"),
    ("Applications", MAM + "/mobileApps"),
    ("Protection des applications iOS", MAM + "/iosManagedAppProtections"),
    ("Protection des applications Android", MAM + "/androidManagedAppProtections"),
    ("Configuration des applications mobiles", MAM + "/targetedManagedAppConfigurations"),
)
e = lambda v: html.escape(str(v))


def table(cols, rows):
    return ("<table><tr>" + "".join(f"<th>{e(c)}</th>" for c in cols) + "</tr>" +
            "".join("<tr>" + "".join(f"<td>{e(c)}</td>" for c in r) + "</tr>" for r in rows) + "</table>")


out, total = [], 0
for titre, path in SECTIONS:
    rows = []
    for o in get_all(path, True):
        n = o.get("displayName") or o.get("name")
        if not n.startswith(PREFIXES):
            continue
        a = sorted(noms.get(x["target"].get("groupId"), "Tous") for x in get_all(f"{path}/{o['id']}/assignments", True))
        rows.append((n, o.get("description") or "", ", ".join(a) or "Non affecté", (o.get("createdDateTime") or "")[:10]))
    total += len(rows)
    out.append(f"<h2>{e(titre)}</h2>" + table(("Nom", "Rôle", "Affecté à", "Créé le"), sorted(rows)))

ETAT = {"enabledForReportingButNotEnforced": "Report-only", "enabled": "Active", "disabled": "Désactivée"}
ca = [(p["displayName"], ETAT[p["state"]]) for p in get_all("/identity/conditionalAccess/policies")]
grp = [(g["displayName"], g.get("description") or "", "Dynamique" if g.get("membershipRule") else "Statique")
       for g in get_all("/groups?$select=displayName,description,membershipRule&$top=999") if g["displayName"].startswith(("GRP-U-", "GRP-D-"))]
glob = [("Inscription MDM automatique", call("GET", "/policies/mobileDeviceManagementPolicies", beta=True)["value"][0]["appliesTo"] == "all"),
        ("Windows LAPS activé dans Entra ID", call("GET", "/policies/deviceRegistrationPolicy", beta=True)["localAdminPassword"]["isEnabled"]),
        ("Appareil sans stratégie = non conforme", call("GET", DM + "/settings", beta=True)["secureByDefault"])]
postes = len(get_all(DM + "/managedDevices?$select=id"))
quand = datetime.datetime.now().strftime("%d/%m/%Y à %H:%M")
page = f"""<!DOCTYPE html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Lab Intune – état de la configuration</title><style>
body{{font:15px/1.5 -apple-system,"Segoe UI",sans-serif;max-width:1000px;margin:40px auto;padding:0 20px;color:#1b1f24}}
h1{{margin-bottom:4px}}h2{{margin-top:32px;font-size:18px}}table{{border-collapse:collapse;width:100%}}
th,td{{text-align:left;padding:7px 10px;border-bottom:1px solid #d8dee4;vertical-align:top}}th{{background:#f3f5f7}}
td:first-child{{font-weight:600}}.note{{background:#f3f5f7;padding:12px 16px;margin:20px 0}}@media print{{body{{margin:0}}tr{{break-inside:avoid}}}}</style>
<h1>Lab Intune et Entra ID – état de la configuration</h1>
<p>Tenant de démo <b>{e(domain)}</b>, relevé le {quand} par lecture directe de Microsoft Graph.</p>
<div class="note"><b>{total} objets Intune</b>, {len(grp)} groupes et {len([c for c in ca if c[0].startswith("CA0")])} règles d'accès conditionnel du lab sont présents dans le tenant.<br>
Ce relevé prouve que la configuration existe et à qui elle est affectée. Postes inscrits : <b>{postes}</b>. L'application des stratégies sur un poste n'a donc pas été testée.</div>
<h2>Réglages globaux</h2>{table(("Réglage", "État"), [(n, "Oui" if v else "Non") for n, v in glob])}
<h2>Accès conditionnel</h2>{table(("Règle", "État"), sorted(ca))}
<h2>Groupes</h2>{table(("Groupe", "Rôle", "Type"), sorted(grp))}
{"".join(out)}</html>"""
dest = sys.argv[1] if len(sys.argv) > 1 else "rapport-lab-intune.html"
open(dest, "w", encoding="utf-8").write(page)
print(f"{dest} : {total} objets, {len(grp)} groupes, {postes} poste(s)")
