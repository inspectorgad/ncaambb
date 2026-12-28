import plistlib

from ncaambb.tools import build_shortcut as bs


def test_shortcut_has_no_token_and_asks_for_one():
    wf = bs.build(2027)
    first = wf["WFWorkflowActions"][0]
    assert first["WFWorkflowActionIdentifier"] == "is.workflow.actions.gettext"
    assert first["WFWorkflowActionParameters"]["WFTextActionText"] == ""
    q = wf["WFWorkflowImportQuestions"][0]
    assert (q["ActionIndex"], q["ParameterKey"]) == (0, "WFTextActionText")
    raw = plistlib.dumps(wf, fmt=plistlib.FMT_BINARY)
    assert b"github_pat_" not in raw and b"ghp_" not in raw


def test_shortcut_sends_each_file_to_its_repo():
    targets = {(f["repo"], f["path"]) for f in bs.files(2027)}
    assert targets == {("ncaambb", "data/manual/2027_team_results.csv"),
                       ("ncaambb", "data/manual/trank_data.csv"),
                       ("ncaawbb", "data/manual/2027_team_results.csv"),
                       ("ncaawbb", "data/manual/2027_super_sked.csv")}


def test_control_flow_blocks_are_closed():
    opened = {}
    for a in bs.build(2027)["WFWorkflowActions"]:
        p = a["WFWorkflowActionParameters"]
        if "GroupingIdentifier" in p:
            opened.setdefault(p["GroupingIdentifier"], []).append(p["WFControlFlowMode"])
    assert opened and all(modes == [0, 2] for modes in opened.values())


def test_every_variable_used_is_set_first():
    set_names, builtins = set(), {"Repeat Item", "Repeat Index"}
    def refs(x):
        if isinstance(x, dict):
            if x.get("Type") == "Variable" and "VariableName" in x:
                yield x["VariableName"]
            for v in x.values():
                yield from refs(v)
        elif isinstance(x, list):
            for v in x:
                yield from refs(v)
    for a in bs.build(2027)["WFWorkflowActions"]:
        p = a["WFWorkflowActionParameters"]
        for name in refs(p):
            assert name in set_names | builtins, name
        if a["WFWorkflowActionIdentifier"].endswith(("setvariable", "appendvariable")):
            set_names.add(p["WFVariableName"])
