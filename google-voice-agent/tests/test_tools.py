"""Offline tests: tools, declarations and the WebSocket bridge with a fake Gemini Live session."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import rahbar_tools as rt  # noqa: E402


def test_demo_data_reconciles():
    raw = json.loads(rt.DEMO_DATA.read_text(encoding="utf-8"))
    assert rt.reconciliation_gap(rt.structure_tax_data(raw, demo=True)) == 0


def test_check_reconciliation_gap_and_zero():
    args = dict(salary_total="1,000,000", assets_total="500000", liabilities_amount="0", previous_year_net_assets="300000",
                foreign_remittance_amount="0", family_contribution_to_expenses="0", inheritance_and_gifts_received="0",
                personal_expenses="700000", gifts_given="none")
    res, tax = rt.run_tool("check_wealth_reconciliation", args)
    assert res["gap"] == 100000 and not res["reconciled"] and tax is None
    res, _ = rt.run_tool("check_wealth_reconciliation", {**args, "personal_expenses": "800000"})
    assert res == {"reconciled": True, "gap": 0}


def test_trigger_tools_return_tax_data():
    res, tax = rt.run_tool("trigger_tax_automation_with_prefilled_data", {})
    assert res["status"] == "automation_triggered" and tax["demo"] is True and tax["salary"]["pay"] == 505688
    fields = {k: "0" for k in rt.FILING_FIELDS}
    fields.update(tax_resident="haan", income_sources="salary, foreign", salary_pay="1,20,000")
    res, tax = rt.run_tool("trigger_tax_automation_with_user_data", fields)
    assert tax["demo"] is False and tax["tax_resident"] is True
    assert tax["income_sources"] == ["salary", "foreign"] and tax["salary"]["pay"] == 120000


def test_declarations_match_livekit_tool_names():
    names = [f.name for f in rt.TOOLS[0].function_declarations]
    assert names == ["check_wealth_reconciliation", "trigger_tax_automation_with_user_data",
                     "trigger_tax_automation_with_prefilled_data"]
    filing = rt.TOOLS[0].function_declarations[1]
    assert len(filing.parameters.properties) == 33 and set(filing.parameters.required) == set(rt.FILING_FIELDS)


class FakeSession:
    """Plays one scripted call: greeting audio + caption, then the demo filing tool, then a goodbye."""

    def __init__(self):
        self.sent_audio, self.tool_responses, self.turn = 0, [], 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def send_client_content(self, **kw):
        pass

    async def send_realtime_input(self, audio=None, text=None, **kw):
        self.sent_audio += 1 if audio else 0

    async def send_tool_response(self, function_responses):
        self.tool_responses += function_responses

    async def receive(self):
        self.turn += 1
        if self.turn == 1:
            part = NS(inline_data=NS(data=b"\x00\x01" * 240))
            yield NS(tool_call=None, server_content=NS(model_turn=NS(parts=[part]), input_transcription=None,
                     output_transcription=NS(text="السلام علیکم"), interrupted=None, turn_complete=False))
            yield NS(tool_call=NS(function_calls=[NS(id="1", name="trigger_tax_automation_with_prefilled_data", args={})]),
                     server_content=None)
        else:
            yield NS(tool_call=None, server_content=NS(model_turn=None, input_transcription=None,
                     output_transcription=NS(text="شکریہ"), interrupted=None, turn_complete=True))


def test_websocket_call_with_fake_gemini(monkeypatch):
    from fastapi.testclient import TestClient

    import server

    fake = FakeSession()
    monkeypatch.setattr(server, "client", lambda: NS(aio=NS(live=NS(connect=lambda **kw: fake))))
    monkeypatch.setattr(server, "AUTOMATION_URL", "")
    events, audio = [], 0
    with TestClient(server.app) as tc:
        assert tc.get("/health").json()["ok"] is True
        assert "Gemini Live" in tc.get("/").text
        with tc.websocket_connect("/ws") as ws:
            ws.send_text(json.dumps({"type": "start", "email": ""}))
            ws.send_bytes(b"\x00\x00" * 640)
            while True:
                m = ws.receive()
                if m.get("bytes"):
                    audio += 1
                    continue
                ev = json.loads(m["text"])
                events.append(ev)
                if ev["type"] in ("ended", "error"):
                    break
    types_seen = [e["type"] for e in events]
    assert audio == 1
    assert types_seen[0] == "ready" and "caption" in types_seen and "tool" in types_seen
    trig = next(e for e in events if e["type"] == "automation_trigger")
    assert trig["tax_data"]["demo"] is True and trig["sessionId"].startswith("gemini-")
    assert fake.tool_responses[0].response["status"] == "automation_triggered"
    assert types_seen[-1] == "ended"
