"""Construction des stratégies Intune (Settings Catalog et modèles de sécurité)."""
from graph import call
from lab import ensure, get_all

NS = "#microsoft.graph.deviceManagementConfiguration"
DM = "/deviceManagement"


# --- Mini-langage : c = choix, s = valeur simple, sl = liste, cl = liste de choix, g = groupe ---
def c(i, opt, *kids): return ("c", i, opt, kids)
def s(i, val): return ("s", i, val)
def sl(i, *vals): return ("sl", i, vals)
def cl(i, *opts): return ("cl", i, opts)
def g(i, *groups): return ("g", i, groups)


class Node(tuple):
    """Réglage de baseline qui porte ses propres références de modèle."""
    refs = None


def _refs(n):
    vals = [n[k] for k in n if k.endswith("ValueTemplate") and n[k]]
    vals = [x for v in vals for x in (v if isinstance(v, list) else [v])]
    return vals, (n["settingInstanceTemplateId"], [v["settingValueTemplateId"] for v in vals])


def _simple(v):
    return {"@odata.type": NS + ("IntegerSettingValue" if isinstance(v, int) else "StringSettingValue"), "value": v}


class Template:
    """Modèle Intune : donne les références exigées par Graph et les valeurs par défaut."""

    def __init__(self, tid):
        self.meta = call("GET", f"{DM}/configurationPolicyTemplates('{tid}')", beta=True)
        self.items = [t["settingInstanceTemplate"] for t in
                      get_all(f"{DM}/configurationPolicyTemplates('{tid}')/settingTemplates?$top=1000", True)]
        self.idx = {}
        self._walk(self.items)

    def _walk(self, nodes):
        for n in nodes or []:
            vals, refs = _refs(n)
            self.idx.setdefault(n["settingDefinitionId"], refs)
            for v in vals:
                self._walk(v.get("children"))
                self._walk((v.get("defaultValue") or {}).get("children"))


def build(node, tpl=None):
    kind, did, val = node[:3]
    iref, vrefs = getattr(node, "refs", None) or (tpl.idx.get(did, (None, [])) if tpl else (None, []))
    out = {"settingDefinitionId": did}
    if iref:
        out["settingInstanceTemplateReference"] = {"settingInstanceTemplateId": iref}

    def ref(v, n=0):
        if vrefs:
            v["settingValueTemplateReference"] = {"settingValueTemplateId": vrefs[min(n, len(vrefs) - 1)], "useTemplateDefault": False}
        return v

    if kind == "c":
        out["@odata.type"] = NS + "ChoiceSettingInstance"
        out["choiceSettingValue"] = ref({"@odata.type": NS + "ChoiceSettingValue", "value": did + val,
                                         "children": [build(k, tpl) for k in node[3]]})
    elif kind == "s":
        out["@odata.type"] = NS + "SimpleSettingInstance"
        out["simpleSettingValue"] = ref(_simple(val))
    elif kind == "sl":
        out["@odata.type"] = NS + "SimpleSettingCollectionInstance"
        out["simpleSettingCollectionValue"] = [ref(_simple(v), n) for n, v in enumerate(val)]
    elif kind == "cl":
        out["@odata.type"] = NS + "ChoiceSettingCollectionInstance"
        out["choiceSettingCollectionValue"] = [ref({"value": did + v, "children": []}, n) for n, v in enumerate(val)]
    elif kind == "g":
        out["@odata.type"] = NS + "GroupSettingCollectionInstance"
        out["groupSettingCollectionValue"] = [ref({"children": [build(k, tpl) for k in grp]}, n) for n, grp in enumerate(val)]
    return out


def defaults(node):
    """Traduit un réglage de baseline vers sa valeur recommandée ; None s'il n'en a pas."""
    r = _defaults(node)
    if r:
        r = Node(r)
        r.refs = _refs(node)[1]
    return r


def _defaults(node):
    did, t = node["settingDefinitionId"], node["@odata.type"]
    kids = lambda v: [k for k in (defaults(n) for n in v.get("children") or []) if k]
    opt = lambda d: d["settingDefinitionOptionId"][len(did):]
    if "ChoiceSettingInstance" in t:
        d = node["choiceSettingValueTemplate"].get("defaultValue")
        return c(did, opt(d), *kids(d)) if d else None
    if "SimpleSettingInstance" in t:
        d = node["simpleSettingValueTemplate"].get("defaultValue")
        return s(did, d["constantValue"]) if d else None
    if "SimpleSettingCollection" in t:
        v = [x["defaultValue"]["constantValue"] for x in node["simpleSettingCollectionValueTemplate"] if x.get("defaultValue")]
        return sl(did, *v) if v else None
    if "ChoiceSettingCollection" in t:
        v = [opt(x["defaultValue"]) for x in node["choiceSettingCollectionValueTemplate"] if x.get("defaultValue")]
        return cl(did, *v) if v else None
    grps = [k for k in (kids(v) for v in node["groupSettingCollectionValueTemplate"]) if k]
    return g(did, *grps) if grps else None


def target(group=None, filt=None, exclude=False):
    kind = "exclusionGroup" if exclude else "group" if group else "allDevices"
    t = {"@odata.type": f"#microsoft.graph.{kind}AssignmentTarget"}
    if group:
        t["groupId"] = group
    if filt:
        t |= {"deviceAndAppManagementAssignmentFilterId": filt, "deviceAndAppManagementAssignmentFilterType": "include"}
    return t


def assign(path, oid, *targets, key="assignments"):
    call("POST", f"{path}/{oid}/assign", {key: [{"target": t} for t in targets]}, beta=True)


def policy(name, desc, settings, *targets, tpl=None):
    body = {"description": desc, "platforms": "windows10", "technologies": "mdm", "roleScopeTagIds": ["0"],
            "settings": [{"@odata.type": NS + "Setting", "settingInstance": build(x, tpl)} for x in settings]}
    if tpl:
        body |= {"platforms": tpl.meta["platforms"], "technologies": tpl.meta["technologies"],
                 "templateReference": {"templateId": tpl.meta["id"]}}
    p, _ = ensure(f"{DM}/configurationPolicies", name, body, key="name", beta=True)
    if targets:
        assign(f"{DM}/configurationPolicies", p["id"], *targets)
    return p
