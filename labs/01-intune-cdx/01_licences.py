"""Phase 1 : inventaire des licences (lecture seule)."""
from graph import call
from lab import check_tenant

ATTENDU = [
    ("Intune Plan 1", "INTUNE_A"), ("Entra ID P1", "AAD_PREMIUM"), ("Entra ID P2", "AAD_PREMIUM_P2"),
    ("Defender for Business", "MDE_SMB"), ("Windows Business", "WINBIZ"),
    ("Microsoft 365 Apps for business", "OFFICE_BUSINESS"),
    ("Windows Enterprise E3 (Remediations)", "WIN10_PRO_ENT_SUB"),
    ("Autopatch (MAJ feature, qualité, pilotes)", "WINDOWSUPDATEFORBUSINESS_DEPLOYMENTSERVICE"), ("Intune Suite", "INTUNE_SUITE"),
]
check_tenant()
skus = call("GET", "/subscribedSkus")["value"]
print("\n| Licence | Utilisées | Total |\n|---|---|---|")
for s in skus:
    print(f"| {s['skuPartNumber']} | {s['consumedUnits']} | {s['prepaidUnits']['enabled']} |")
plans = {p["servicePlanName"]: s["skuPartNumber"] for s in skus for p in s["servicePlans"]}
print("\n| Fonction | Incluse | Via |\n|---|---|---|")
for nom, plan in ATTENDU:
    print(f"| {nom} | {'oui' if plan in plans else 'non'} | {plans.get(plan, '-')} |")
