"""Connexion Microsoft Graph (device code) et petit client REST pour le lab Intune CDX.

Usage : python graph.py login <domaine.onmicrosoft.com>
Le cache de jetons est stocké hors du dépôt (variable LAB_TOKEN_CACHE).
"""
import json, os, sys, msal, requests

CLIENT_ID = "14d82eec-204b-4c2f-b7e8-296a70dab67e"  # Microsoft Graph Command Line Tools (client public)
SCOPES = [
    "User.ReadWrite.All", "Group.ReadWrite.All", "Directory.ReadWrite.All",
    "Policy.ReadWrite.ConditionalAccess", "Policy.Read.All", "Application.Read.All",
    "DeviceManagementConfiguration.ReadWrite.All", "DeviceManagementApps.ReadWrite.All",
    "DeviceManagementServiceConfig.ReadWrite.All", "DeviceManagementManagedDevices.ReadWrite.All",
    "DeviceManagementRBAC.ReadWrite.All", "Organization.Read.All",
    "RoleManagement.ReadWrite.Directory",       # rôles admin (break-glass, admin Intune)
    "Policy.ReadWrite.MobilityManagement",      # inscription automatique MDM
    "Policy.ReadWrite.DeviceConfiguration",     # LAPS et admins locaux côté Entra
    "DeviceManagementScripts.ReadWrite.All",    # scripts PowerShell et custom compliance
    "Application.ReadWrite.All",                # service principal Intune Provisioning Client
]
CACHE = os.environ.get("LAB_TOKEN_CACHE", os.path.expanduser("~/.lab_intune_token.json"))
TENANT_FILE = os.path.expanduser("~/.lab_intune_tenant")


def _app(tenant):
    cache = msal.SerializableTokenCache()
    if os.path.exists(CACHE):
        cache.deserialize(open(CACHE).read())
    app = msal.PublicClientApplication(CLIENT_ID, authority=f"https://login.microsoftonline.com/{tenant}", token_cache=cache)
    return app, cache


def _save(cache):
    if cache.has_state_changed:
        with open(CACHE, "w") as f:
            f.write(cache.serialize())
        os.chmod(CACHE, 0o600)


def token():
    tenant = open(TENANT_FILE).read().strip()
    app, cache = _app(tenant)
    accts = app.get_accounts()
    res = app.acquire_token_silent(SCOPES, account=accts[0]) if accts else None
    if not res or "access_token" not in res:
        sys.exit("Pas de jeton valide : relancer `python graph.py login <tenant>`.")
    _save(cache)
    return res["access_token"]


def call(method, path, body=None, beta=False):
    base = "https://graph.microsoft.com/" + ("beta" if beta else "v1.0")
    url = path if path.startswith("http") else base + path
    r = requests.request(method, url, headers={"Authorization": "Bearer " + token(), "Content-Type": "application/json"},
                         data=json.dumps(body) if body is not None else None)
    if r.status_code >= 400:
        raise RuntimeError(f"{method} {path} -> {r.status_code}: {r.text[:500]}")
    return r.json() if r.text else {}


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "login":
    tenant = sys.argv[2]
    open(TENANT_FILE, "w").write(tenant)
    app, cache = _app(tenant)
    flow = app.initiate_device_flow(scopes=SCOPES)
    print(flow["message"], flush=True)
    res = app.acquire_token_by_device_flow(flow)
    _save(cache)
    print("OK" if "access_token" in res else res.get("error_description"))
