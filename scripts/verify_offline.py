"""Exercise recovered proposal code against a synthetic bridge, with networking blocked."""

import ast
import copy
import gzip
import json
from pathlib import Path
import socket
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"


def block_network(*args, **kwargs):
    raise AssertionError("Network access is disabled in this verification")


socket.socket.connect = block_network
socket.create_connection = block_network
sys.path.insert(0, str(SOURCE))

from tiassist.actions import Proposer
from tiassist.bridge import BridgeOffline
from tiassist.proposals import ProposalStore
from tiassist import diff, digest, parse, saves
from tiassist.history import SnapshotStore, campaign_id
from tiassist.names import Names as GameNames


class Names:
    to_display = {}

    def resolve(self, value):
        return value

    def decorate(self, value):
        return value


class SyntheticBridge:
    def __init__(self):
        self.weight = 1
        self.calls = []
        self.preview_offline = False
        self.lose_response = False

    def research(self):
        if self.preview_offline:
            raise BridgeOffline("Synthetic unavailable preview")
        return {"slots": [{"slot": 0, "weight": self.weight}]}

    def set_research_priority(self, slot, value):
        self.calls.append({"slot": slot, "value": value})
        before = self.weight
        self.weight = value
        if self.lose_response:
            raise BridgeOffline("Synthetic response lost after applying the change")
        return {"synthetic": True, "before": before, "weight": value}


def verify():
    findings = []

    def record(name, evidence, classification="test-verified"):
        findings.append({"check": name, "classification": classification, "evidence": evidence})

    tree = ast.parse((SOURCE / "tiassist/mcp_server.py").read_text())
    tools = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and any(
            isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == "tool"
            for d in node.decorator_list
        ):
            tools.append(node.name)
    assert len(tools) == 48
    record("MCP registration count", {"count": len(tools), "method": "Python AST", "names": tools})

    with tempfile.TemporaryDirectory(prefix="ti-presentation-") as temporary:
        temporary = Path(temporary)
        raw = json.loads((ROOT / "examples/synthetic-save.json").read_text())
        zipped = temporary / "synthetic.json.gz"
        with gzip.open(zipped, "wt") as handle:
            json.dump(raw, handle)
        decoded = saves.read_save(zipped)
        state = parse.extract(parse.Save(decoded), GameNames(temporary / "no-localization"))
        assert state["faction"]["name"] == "Synthetic faction"
        assert "Synthetic faction" in digest.render(state)
        after = copy.deepcopy(state)
        after["days_in_campaign"] += 1
        after["date"] = "2040-01-02"
        after["faction"]["resources"]["Influence"] = 75
        delta = diff.diff_states(state, after)
        assert delta["resources"]["Influence"]["delta"] == -5
        assert "Influence" in diff.render(delta)
        record("Synthetic save read and diff", "Gzip decode, ID indexing, extraction, digest and -5 Influence delta")
        snapshots = SnapshotStore(temporary / "synthetic-snapshots.db")
        assert snapshots.record(state, "synthetic-before", 1)
        assert not snapshots.record(state, "synthetic-before", 1)
        snapshots.record(after, "synthetic-after", 2)
        assert snapshots.previous(campaign_id(after), after["days_in_campaign"])["state"] == state
        other_campaign = copy.deepcopy(after)
        other_campaign["campaign_started"] = "2041-01-01T00:00:00"
        assert snapshots.previous(campaign_id(other_campaign), 100) is None
        assert diff.diff_states(after, state)["reloaded"] is True
        snapshots.close()
        record("Synthetic snapshot history", "Duplicate save refused, earlier snapshot selected, separate campaign isolated, rewind flagged")
        store = ProposalStore(temporary / "synthetic-proposals.db")
        bridge = SyntheticBridge()
        proposer = Proposer(store, bridge, Names())

        rejected = proposer.propose("set_research_priority", slot=0, value=3)
        assert rejected["status"] == "pending" and bridge.calls == []
        record("Proposal creation", "Pending row with preview and zero simulated writes")
        proposer.reject(rejected["id"])
        try:
            proposer.approve(rejected["id"])
        except ValueError:
            pass
        else:
            raise AssertionError("Rejected proposal was accepted")
        assert bridge.calls == []
        record("Rejected proposal", "Approval raises ValueError with zero simulated writes")

        approved = proposer.propose("set_research_priority", slot=0, value=2)
        result = proposer.approve(approved["id"])
        assert result["status"] == "executed" and len(bridge.calls) == 1
        try:
            proposer.approve(approved["id"])
        except ValueError:
            pass
        else:
            raise AssertionError("Sequential duplicate was accepted")
        assert len(bridge.calls) == 1
        record("Sequential approval", "One simulated write, executed status, sequential duplicate refused")

        stale = proposer.propose("set_research_priority", slot=0, value=3)
        previous_preview = stale["preview"]
        bridge.weight = 0
        result = proposer.approve(stale["id"])
        assert result["status"] == "executed" and bridge.weight == 3
        record("Stale preview gap", {"preview": previous_preview, "state_before_approval": 0,
               "observed": "Approval still executes in the stub", "acceptance_test": "stale proposal must be refused",
               "acceptance_status": "not implemented"})

        bridge.preview_offline = True
        blind = proposer.propose("set_research_priority", slot=0, value=1)
        assert "previewError" in blind["preview"]
        result = proposer.approve(blind["id"])
        assert result["status"] == "executed"
        record("Unavailable preview gap", "Preview error remains approvable and the stub executes")

        bridge.preview_offline = False
        uncertain = proposer.propose("set_research_priority", slot=0, value=2)
        bridge.lose_response = True
        result = proposer.approve(uncertain["id"])
        assert result["status"] == "failed" and bridge.weight == 2
        record("Lost response gap", "Stored status is failed although the stub changed state before raising")
        store.close()

    return {"fixture": "fully synthetic", "network": "blocked before project imports",
            "game_actions": 0, "checks": findings,
            "limits": ["No Unity/BepInEx runtime", "No live game or original campaign",
                       "No concurrent approval test", "No performance or campaign outcome comparison"]}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
