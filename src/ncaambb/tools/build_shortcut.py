"""Write the unsigned iPhone Shortcut described in data/manual/IPHONE_SHORTCUT.md.

    python -m ncaambb.tools.build_shortcut [season]

Writes data/manual/Refresh_Torvik_unsigned.shortcut. It holds no token: on
import, iOS asks for the GitHub token and puts it in the first action. Sign it
on a Mac before AirDropping it to the phone:

    shortcuts sign --mode anyone --input Refresh_Torvik_unsigned.shortcut \
        --output "Refresh Torvik.shortcut"
"""

from __future__ import annotations

import json
import plistlib
import sys
import uuid
from pathlib import Path

from .. import DATA_DIR

OUT = DATA_DIR / "manual" / "Refresh_Torvik_unsigned.shortcut"
OWNER = "inspectorgad"
OBJ = "\ufffc"  # where a variable sits inside a text field


def files(season: int) -> list[dict]:
    return [
        {"name": "Men's team ratings", "url": f"https://barttorvik.com/{season}_team_results.csv",
         "repo": "ncaambb", "path": f"data/manual/{season}_team_results.csv", "check": "adjoe"},
        {"name": "Men's player stats", "url": f"https://barttorvik.com/getadvstats.php?year={season}&csv=1",
         "repo": "ncaambb", "path": "data/manual/trank_data.csv", "check": str(season)},
        {"name": "Women's team ratings", "url": f"https://barttorvik.com/ncaaw/{season}_team_results.csv",
         "repo": "ncaawbb", "path": f"data/manual/{season}_team_results.csv", "check": "adjoe"},
        {"name": "Women's schedule", "url": f"https://barttorvik.com/ncaaw/{season}_super_sked.csv",
         "repo": "ncaawbb", "path": f"data/manual/{season}_super_sked.csv", "check": "%)"},
    ]


# --- serialization helpers ------------------------------------------------

def var(name: str) -> dict:
    return {"Type": "Variable", "VariableName": name}


def attach(ref: dict) -> dict:
    """A single variable or action output as an action's input."""
    return {"Value": ref, "WFSerializationType": "WFTextTokenAttachment"}


def text(*parts) -> dict:
    """A text field: plain strings and variable references, in order."""
    s, ranges = "", {}
    for p in parts:
        if isinstance(p, str):
            s += p
        else:
            ranges[f"{{{len(s)}, 1}}"] = p
            s += OBJ
    return {"Value": {"string": s, "attachmentsByRange": ranges}, "WFSerializationType": "WFTextTokenString"}


def fields(pairs: list[tuple[str, dict]]) -> dict:
    return {"Value": {"WFDictionaryFieldValueItems": [
        {"WFItemType": 0, "WFKey": text(k), "WFValue": v} for k, v in pairs]},
        "WFSerializationType": "WFDictionaryFieldValue"}


class Builder:
    def __init__(self):
        self.actions: list[dict] = []

    def add(self, ident: str, **params) -> dict:
        """Append an action; returns a reference to its output."""
        uid = str(uuid.uuid4()).upper()
        self.actions.append({"WFWorkflowActionIdentifier": f"is.workflow.actions.{ident}",
                             "WFWorkflowActionParameters": {"UUID": uid, **params}})
        return {"Type": "ActionOutput", "OutputUUID": uid, "OutputName": ident}

    def set(self, name: str, ref: dict) -> None:
        self.add("setvariable", WFVariableName=name, WFInput=attach(ref))

    def value(self, key: str, of: dict) -> dict:
        return self.add("getvalueforkey", WFGetDictionaryValueType="Value",
                        WFDictionaryKey=key, WFInput=attach(of))

    def stop_if(self, subject: dict, condition: int, compare, message: str) -> None:
        """If <subject> <condition> <compare>: show <message> and stop."""
        group = str(uuid.uuid4()).upper()
        params = {"GroupingIdentifier": group, "WFControlFlowMode": 0, "WFCondition": condition,
                  "WFInput": {"Type": "Variable", "Variable": attach(subject)}}
        if compare is not None:
            params["WFConditionalActionString"] = compare
        self.add("conditional", **params)
        self.add("alert", WFAlertActionTitle="Torvik refresh", WFAlertActionMessage=message,
                 WFAlertActionCancelButtonShown=False)
        self.add("exit")
        self.add("conditional", GroupingIdentifier=group, WFControlFlowMode=2)

    def repeat_each(self, over: dict):
        group = str(uuid.uuid4()).upper()
        self.add("repeat.each", GroupingIdentifier=group, WFControlFlowMode=0, WFInput=attach(over))
        return group

    def end_repeat(self, group: str) -> None:
        self.add("repeat.each", GroupingIdentifier=group, WFControlFlowMode=2)


CONTAINS, NOT_CONTAINS, HAS_VALUE, NO_VALUE = 99, 999, 100, 101


def build(season: int) -> dict:
    b = Builder()
    # A. the token (asked for on import, never stored in the file)
    tok = b.add("gettext", WFTextActionText="")
    b.set("Token", tok)
    # B. the list of files
    lst = b.add("gettext", WFTextActionText=json.dumps({"files": files(season)}, indent=1))
    d = b.add("detect.dictionary", WFInput=attach(lst))
    b.set("Files", b.value("files", d))

    # C. download and check all four; nothing is uploaded unless all pass
    g = b.repeat_each(var("Files"))
    b.set("URL", b.value("url", var("Repeat Item")))
    body = b.add("downloadurl", WFURL=text(var("URL")), WFHTTPMethod="GET")
    b.set("Body", body)
    txt = b.add("detect.text", WFInput=attach(var("Body")))
    b.set("BodyText", txt)
    b.stop_if(var("BodyText"), CONTAINS, "<html",
              "Torvik sent a web page instead of a file. Nothing was uploaded. Try again later, "
              "or use the download buttons in Safari.")
    b.set("Check", b.value("check", var("Repeat Item")))
    b.stop_if(var("BodyText"), NOT_CONTAINS, text(var("Check")),
              "A Torvik file didn't download properly. Nothing was uploaded. Try again later.")
    enc = b.add("base64encode", WFBase64LineBreakMode="None", WFInput=attach(var("Body")))
    b.add("appendvariable", WFVariableName="Encoded", WFInput=attach(enc))
    b.end_repeat(g)

    # D. upload all four
    auth = [("Authorization", text("Bearer ", var("Token"))),
            ("Accept", text("application/vnd.github+json"))]
    g = b.repeat_each(var("Files"))
    item = b.add("getitemfromlist", WFItemSpecifier="Item At Index",
                 WFItemIndex=attach(var("Repeat Index")), WFInput=attach(var("Encoded")))
    b.set("Content", item)
    b.set("Repo", b.value("repo", var("Repeat Item")))
    b.set("Path", b.value("path", var("Repeat Item")))
    api = b.add("gettext", WFTextActionText=text(
        f"https://api.github.com/repos/{OWNER}/", var("Repo"), "/contents/", var("Path")))
    b.set("API", api)
    cur = b.add("downloadurl", WFURL=text(var("API")), WFHTTPMethod="GET",
                ShowHeaders=True, WFHTTPHeaders=fields(auth))
    b.set("SHA", b.value("sha", cur))
    put = b.add("downloadurl", WFURL=text(var("API")), WFHTTPMethod="PUT", ShowHeaders=True,
                WFHTTPHeaders=fields(auth), WFHTTPBodyType="JSON",
                WFJSONValues=fields([("message", text("Torvik files from iPhone")),
                                     ("content", text(var("Content"))),
                                     ("sha", text(var("SHA"))),
                                     ("branch", text("main"))]))
    b.set("Reply", put)
    b.set("Commit", b.value("commit", var("Reply")))
    b.stop_if(var("Commit"), NO_VALUE, None,
              "GitHub refused an upload. Check that the token is right, not expired, and has "
              "Contents read and write on ncaambb and ncaawbb.")
    b.end_repeat(g)
    b.add("notification", WFNotificationActionTitle="Torvik refresh",
          WFNotificationActionBody="Torvik files uploaded. The dashboards refresh within 30 minutes.")

    return {
        "WFWorkflowClientVersion": "2302.0.4",
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowIcon": {"WFWorkflowIconStartColor": 463140863, "WFWorkflowIconGlyphNumber": 61440},
        "WFWorkflowTypes": [],
        "WFWorkflowInputContentItemClasses": [],
        "WFWorkflowHasShortcutInputVariables": False,
        "WFWorkflowImportQuestions": [{
            "ActionIndex": 0, "Category": "Parameter", "ParameterKey": "WFTextActionText",
            "DefaultValue": "",
            "Text": "Paste your GitHub token (fine-grained, Contents read and write on ncaambb and ncaawbb)",
        }],
        "WFWorkflowActions": b.actions,
    }


def main(argv: list[str]) -> None:
    season = int(argv[0]) if argv else 2027
    OUT.write_bytes(plistlib.dumps(build(season), fmt=plistlib.FMT_BINARY))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
