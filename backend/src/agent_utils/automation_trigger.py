import asyncio
import json
from pathlib import Path
from typing import Annotated

from livekit.agents.llm import function_tool
from livekit.agents.voice import RunContext
from pydantic import Field

INCOME_SOURCE_KEYS = {"salary", "property", "other", "business", "capital_gain", "foreign", "agriculture", "none"}
SALARY_KEYS = ["pay", "allowances", "arrears", "reimbursement", "perquisites", "termination_benefits"]


def normalize_yes_no(value) -> bool:
    """Helper to normalize yes/no values to boolean."""
    if isinstance(value, bool):
        return value
    if not value:
        return False
    return str(value).lower().strip() in ["yes", "y", "true", "1", "haan", "ہاں", "هو"]


def to_amount(value) -> int:
    """Whole rupees from spoken/typed input ("1,20,000", "none", "") -> int."""
    if value is None:
        return 0
    text = str(value).strip().lower()
    if text in ("", "none", "zero", "na", "n/a", "no"):
        return 0
    digits = "".join(c for c in text if c.isdigit() or c == ".")
    try:
        return int(round(float(digits))) if digits else 0
    except ValueError:
        return 0


def structure_tax_data(raw: dict, demo: bool = False) -> dict:
    """Shape flat answers into the sections of the IRIS 114(1) return (see automation/iris_portal.py)."""
    sources = raw.get("income_sources", ["salary"])
    if isinstance(sources, str):
        sources = [s.strip().lower().replace(" ", "_") for s in sources.split(",") if s.strip()]
    sources = [s for s in sources if s in INCOME_SOURCE_KEYS] or ["salary"]
    return {
        "schema_version": 2,
        "demo": demo,
        "tax_resident": normalize_yes_no(raw.get("tax_resident", True)),
        "income_sources": sources,
        "salary": {
            **{k: to_amount(raw.get(f"salary_{k}")) for k in SALARY_KEYS},
            "exempt": to_amount(raw.get("salary_exempt")),
            "tax_deducted": to_amount(raw.get("tax_deducted_from_salary")),
        },
        "deductions": {
            "zakat": to_amount(raw.get("zakat_paid")),
            "education_expenses": to_amount(raw.get("education_expenses")),
            "children_count": to_amount(raw.get("children_for_education")),
        },
        "assets": {
            "cash_in_hand": to_amount(raw.get("cash_in_hand")),
            "household_effects": to_amount(raw.get("household_effects")),
            "personal_items": to_amount(raw.get("personal_items")),
            "other_assets": to_amount(raw.get("other_assets_value")),
            "other_assets_description": raw.get("other_assets_description") or "",
        },
        "liabilities": {
            "amount": to_amount(raw.get("liabilities_amount")),
            "description": raw.get("liabilities_description") or "",
        },
        "previous_net_assets": to_amount(raw.get("previous_year_net_assets")),
        "inflows": {
            "foreign_remittance": {
                "amount": to_amount(raw.get("foreign_remittance_amount")),
                "sender_name": raw.get("remittance_sender_name") or "",
                "relation": raw.get("remittance_sender_relation") or "",
                "country": raw.get("remittance_country") or "",
            },
            "family_contribution": to_amount(raw.get("family_contribution_to_expenses")),
        },
        "outflows": {"personal_expenses": to_amount(raw.get("personal_expenses"))},
        # Need details we don't collect by voice; the user adds these on IRIS after reviewing
        "manual_items": {
            "bank_balance": to_amount(raw.get("bank_balance")),
            "vehicles_value": to_amount(raw.get("vehicles_value")),
            "property_value": to_amount(raw.get("property_value")),
            "inheritance": to_amount(raw.get("inheritance")),
            "gifts_received": to_amount(raw.get("gifts_received")),
            "gifts_given": to_amount(raw.get("gifts_given")),
        },
    }


def reconciliation_gap(data: dict) -> int:
    """IRIS requires: inflows - outflows - increase in net assets == 0 (the 'Unreconciled Amount')."""
    salary_income = sum(data["salary"][k] for k in SALARY_KEYS)
    assets = sum(v for k, v in data["assets"].items() if k != "other_assets_description")
    manual = data["manual_items"]
    assets += manual["bank_balance"] + manual["vehicles_value"] + manual["property_value"]
    net_assets = assets - data["liabilities"]["amount"]
    increase = net_assets - data["previous_net_assets"]
    inflows = (salary_income + data["inflows"]["foreign_remittance"]["amount"] + data["inflows"]["family_contribution"]
               + manual["inheritance"] + manual["gifts_received"])
    # Verified against IRIS: tax deducted at source is not an outflow in its reconciliation
    outflows = data["outflows"]["personal_expenses"] + manual["gifts_given"]
    return inflows - outflows - increase


async def send_automation_trigger_to_frontend(context: RunContext, tax_data: dict) -> bool:
    """Send automation trigger message to frontend via LiveKit data channel."""
    try:
        from livekit.agents.job import get_job_context

        room = get_job_context().room
        message = json.dumps({"type": "automation_trigger", "tax_data": tax_data})
        await room.local_participant.publish_data(message.encode("utf-8"), reliable=True, topic="automation")
        print("[Automation Trigger] ✅ Sent automation trigger to frontend")
        return True
    except Exception as e:
        print(f"[Automation Trigger] ❌ Error sending to frontend: {e}")
        return False


async def _start_automation_and_end_call(context: RunContext, tax_data: dict, urdu_message: str) -> str:
    await context.session.generate_reply(instructions=f"Say this message in Urdu: {urdu_message}")
    await asyncio.sleep(4)  # let the message play before the call ends
    if not await send_automation_trigger_to_frontend(context, tax_data):
        return json.dumps({"status": "error", "message": "Failed to send automation trigger to frontend."})
    await asyncio.sleep(1)
    try:
        from livekit.agents.job import get_job_context

        get_job_context().shutdown(reason="Automation triggered, ending voice session")
    except Exception as e:
        print(f"[Automation Trigger] ⚠️ Error shutting down: {e}")
    return json.dumps({"status": "automation_triggered", "message": "Automation started; the voice session is ending."})


Amount = Annotated[str, Field(description="Amount in PKR, numbers only; '0' if none")]


@function_tool()
async def check_wealth_reconciliation(
    context: RunContext,
    salary_total: Annotated[str, Field(description="Total salary for the year (all salary parts added), PKR")],
    assets_total: Annotated[str, Field(description="All assets at 30 June added together (cash, household, personal items, other, bank, vehicles, property), PKR")],
    liabilities_amount: Amount,
    previous_year_net_assets: Amount,
    foreign_remittance_amount: Amount,
    family_contribution_to_expenses: Amount,
    inheritance_and_gifts_received: Amount,
    personal_expenses: Amount,
    gifts_given: Amount,
) -> str:
    """
    Check the wealth statement adds up BEFORE triggering the automation. IRIS rejects returns where
    income + money received - expenses does not equal the change in net assets.
    Returns the gap in PKR: 0 means it reconciles. If not 0, explain the gap to the user in Urdu and ask
    which figure to correct (usually personal expenses), then check again.
    """
    data = structure_tax_data({
        "salary_pay": salary_total,
        "other_assets_value": assets_total,
        "liabilities_amount": liabilities_amount,
        "previous_year_net_assets": previous_year_net_assets,
        "foreign_remittance_amount": foreign_remittance_amount,
        "family_contribution_to_expenses": family_contribution_to_expenses,
        "gifts_received": inheritance_and_gifts_received,
        "personal_expenses": personal_expenses,
        "gifts_given": gifts_given,
    })
    gap = reconciliation_gap(data)
    if gap == 0:
        return json.dumps({"reconciled": True, "gap": 0})
    hint = ("unexplained money: income exceeds expenses plus asset growth; personal expenses may be too low"
            if gap > 0 else "assets grew more than the money available; an income or receipt may be missing")
    return json.dumps({"reconciled": False, "gap": gap, "hint": hint})


@function_tool()
async def trigger_tax_automation_with_user_data(
    context: RunContext,
    tax_resident: Annotated[str, Field(description="Tax resident of Pakistan for the tax year: yes or no")],
    income_sources: Annotated[str, Field(description="Comma-separated from: salary, property, other, business, capital_gain, foreign, agriculture, none")],
    salary_pay: Annotated[str, Field(description="Basic pay / wages for the year, PKR")],
    salary_allowances: Amount,
    salary_arrears: Amount,
    salary_reimbursement: Annotated[str, Field(description="Expense reimbursements from employer, PKR; '0' if none")],
    salary_perquisites: Annotated[str, Field(description="Value of perquisites (car, house etc. provided by employer), PKR; '0' if none")],
    salary_termination_benefits: Amount,
    salary_exempt: Annotated[str, Field(description="Part of salary exempt from tax, PKR; '0' if none")],
    tax_deducted_from_salary: Amount,
    zakat_paid: Amount,
    education_expenses: Annotated[str, Field(description="Children's tuition fee paid (section 60D), PKR; '0' if none")],
    children_for_education: Annotated[str, Field(description="Number of children the tuition fee was paid for; '0' if no tuition fee")],
    cash_in_hand: Amount,
    household_effects: Annotated[str, Field(description="Value of household effects (furniture, appliances), PKR")],
    personal_items: Annotated[str, Field(description="Value of personal items (jewellery, watches etc.), PKR")],
    other_assets_value: Amount,
    other_assets_description: Annotated[str, Field(description="Short description of other assets, or ''")],
    liabilities_amount: Amount,
    liabilities_description: Annotated[str, Field(description="Short description of loans / amounts owed, or ''")],
    previous_year_net_assets: Annotated[str, Field(description="Net assets declared in last year's wealth statement, PKR; '0' if first return")],
    foreign_remittance_amount: Amount,
    remittance_sender_name: Annotated[str, Field(description="Who sent the remittance, or ''")],
    remittance_sender_relation: Annotated[str, Field(description="Relation with the sender (e.g. Brother), or ''")],
    remittance_country: Annotated[str, Field(description="Country the remittance came from, English name (e.g. United Arab Emirates), or ''")],
    family_contribution_to_expenses: Amount,
    personal_expenses: Annotated[str, Field(description="Total personal / household expenses for the year, PKR")],
    bank_balance: Amount,
    vehicles_value: Amount,
    property_value: Amount,
    inheritance: Amount,
    gifts_received: Amount,
    gifts_given: Amount,
) -> str:
    """
    Call only after: all answers are collected, check_wealth_reconciliation returned gap 0, and you read a
    short summary back to the user in Urdu and they said yes. Starts the IRIS automation and ends the call.
    """
    try:
        raw = {k: v for k, v in locals().items() if k != "context"}
        tax_data = structure_tax_data(raw, demo=False)
        return await _start_automation_and_end_call(
            context, tax_data,
            "آپ کی تمام معلومات جمع ہو گئی ہیں۔ اب ہم FBR پورٹل پر آپ کا ریٹرن تیار کر رہے ہیں۔ "
            "لاگ ان کے لیے اسکرین پر دکھایا گیا کیپچا درج کریں، اور جمع کرانے سے پہلے آپ سے تصدیق لی جائے گی۔ شکریہ!",
        )
    except Exception as e:
        return json.dumps({"status": "error", "message": f"Error triggering automation: {e}"})


@function_tool()
async def trigger_tax_automation_with_prefilled_data(context: RunContext) -> str:
    """
    DEMO ONLY. Call when the user asks to use the default / pre-filled / saved data
    (e.g. "use the default data", "پہلے سے محفوظ معلومات استعمال کریں"). Fills the return with the stored demo
    figures and saves it as a draft on IRIS; it never submits.
    """
    try:
        raw = json.loads((Path(__file__).parent / "tax_filing_data.json").read_text(encoding="utf-8"))
        tax_data = structure_tax_data(raw, demo=True)
        return await _start_automation_and_end_call(
            context, tax_data,
            "ہم پہلے سے محفوظ معلومات استعمال کر رہے ہیں۔ لاگ ان کے لیے اسکرین پر دکھایا گیا کیپچا درج کریں۔ شکریہ!",
        )
    except Exception as e:
        return json.dumps({"status": "error", "message": f"Error triggering automation: {e}"})
