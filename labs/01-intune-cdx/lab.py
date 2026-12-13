"""Fonctions communes du lab : garde-fou sur le tenant et créations idempotentes."""
import re, secrets, string, time
from graph import TENANT_FILE, call

SKU_BP = "cbdc14ab-d96c-4c30-b9f4-6ada7cdc1d46"  # SPB = Microsoft 365 Business Premium


def check_tenant():
    """Refuse de continuer si le jeton ne vise pas le tenant de démo CDX attendu."""
    domain = open(TENANT_FILE).read().strip().lower()
    if not re.fullmatch(r"m365[a-z]?\d+\.onmicrosoft\.com", domain):
        raise SystemExit(f"{domain} ne ressemble pas à un tenant de démo CDX : arrêt.")
    org = call("GET", "/organization")["value"][0]
    if domain not in [d["name"].lower() for d in org["verifiedDomains"]]:
        raise SystemExit(f"Le jeton vise {org['displayName']}, pas {domain} : arrêt.")
    print(f"Tenant vérifié : {domain}")
    return domain


def get_all(path, beta=False):
    out = []
    while path:
        page = call("GET", path, beta=beta)
        out += page.get("value", [])
        path = page.get("@odata.nextLink")
    return out


def ensure(path, name, body, key="displayName", beta=False):
    """Crée l'objet s'il n'existe pas déjà sous ce nom. Retourne (objet, créé)."""
    for o in get_all(path, beta):
        if (o.get(key) or "").lower() == name.lower():
            print(f"  =  {name}")
            return o, False
    o = call("POST", path, {key: name, **body}, beta=beta)
    print(f"  +  {name}")
    return o, True


def retry(fn, tries=8, wait=5):
    """Entra ID met quelques secondes à répliquer un objet tout juste créé."""
    for i in range(tries):
        try:
            return fn()
        except RuntimeError as e:
            if i == tries - 1 or not re.search(r"-> (400|404|429|5\d\d)", str(e)):
                raise
            time.sleep(wait)


def random_password():
    """Mot de passe aléatoire jamais affiché : il se réinitialise dans le portail."""
    chars = string.ascii_letters + string.digits + "!#%*-_+"
    return "Aa1!" + "".join(secrets.choice(chars) for _ in range(28))


def group_id(name):
    r = call("GET", f"/groups?$filter=displayName eq '{name}'&$select=id")["value"]
    if len(r) != 1:
        raise SystemExit(f"Groupe {name} : {len(r)} résultat(s), 1 attendu.")
    return r[0]["id"]
