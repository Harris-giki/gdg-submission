"""Rahbar's tools for Gemini Live: declarations plus the code that runs them.

The data shaping and the IRIS reconciliation check are the same as in the LiveKit agent
(backend/src/agent_utils/automation_trigger.py), so both pipelines hand the automation server
identical `tax_data`. They are copied here, without LiveKit imports, so this folder runs on its own.
"""
from __future__ import annotations

import json
from pathlib import Path

from google.genai import types

INCOME_SOURCE_KEYS = {"salary", "property", "other", "business", "capital_gain", "foreign", "agriculture", "none"}
SALARY_KEYS = ["pay", "allowances", "arrears", "reimbursement", "perquisites", "termination_benefits"]
DEMO_DATA = Path(__file__).with_name("tax_filing_data.json")


def normalize_yes_no(value) -> bool:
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
    """Shape flat answers into the sections of the IRIS 114(1) return (see backend/src/automation/iris_portal.py)."""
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
    increase = assets - data["liabilities"]["amount"] - data["previous_net_assets"]
    inflows = (salary_income + data["inflows"]["foreign_remittance"]["amount"] + data["inflows"]["family_contribution"]
               + manual["inheritance"] + manual["gifts_received"])
    outflows = data["outflows"]["personal_expenses"] + manual["gifts_given"]
    return inflows - outflows - increase


# ------------------------------------------------------------------ declarations
AMOUNT = "Amount in PKR, numbers only; '0' if none"

def _params(fields: dict[str, str]) -> types.Schema:
    return types.Schema(
        type=types.Type.OBJECT,
        properties={k: types.Schema(type=types.Type.STRING, description=d) for k, d in fields.items()},
        required=list(fields),
    )

RECON_FIELDS = {
    "salary_total": "Total salary for the year (all salary parts added), PKR",
    "assets_total": "All assets at 30 June added together (cash, household, personal items, other, bank, vehicles, property), PKR",
    "liabilities_amount": AMOUNT,
    "previous_year_net_assets": AMOUNT,
    "foreign_remittance_amount": AMOUNT,
    "family_contribution_to_expenses": AMOUNT,
    "inheritance_and_gifts_received": AMOUNT,
    "personal_expenses": AMOUNT,
    "gifts_given": AMOUNT,
}

FILING_FIELDS = {
    "tax_resident": "Tax resident of Pakistan for the tax year: yes or no",
    "income_sources": "Comma-separated from: salary, property, other, business, capital_gain, foreign, agriculture, none",
    "salary_pay": "Basic pay / wages for the year, PKR",
    "salary_allowances": AMOUNT,
    "salary_arrears": AMOUNT,
    "salary_reimbursement": "Expense reimbursements from employer, PKR; '0' if none",
    "salary_perquisites": "Value of perquisites (car, house etc. provided by employer), PKR; '0' if none",
    "salary_termination_benefits": AMOUNT,
    "salary_exempt": "Part of salary exempt from tax, PKR; '0' if none",
    "tax_deducted_from_salary": AMOUNT,
    "zakat_paid": AMOUNT,
    "education_expenses": "Children's tuition fee paid (section 60D), PKR; '0' if none",
    "children_for_education": "Number of children the tuition fee was paid for; '0' if no tuition fee",
    "cash_in_hand": AMOUNT,
    "household_effects": "Value of household effects (furniture, appliances), PKR",
    "personal_items": "Value of personal items (jewellery, watches etc.), PKR",
    "other_assets_value": AMOUNT,
    "other_assets_description": "Short description of other assets, or ''",
    "liabilities_amount": AMOUNT,
    "liabilities_description": "Short description of loans / amounts owed, or ''",
    "previous_year_net_assets": "Net assets declared in last year's wealth statement, PKR; '0' if first return",
    "foreign_remittance_amount": AMOUNT,
    "remittance_sender_name": "Who sent the remittance, or ''",
    "remittance_sender_relation": "Relation with the sender (e.g. Brother), or ''",
    "remittance_country": "Country the remittance came from, English name (e.g. United Arab Emirates), or ''",
    "family_contribution_to_expenses": AMOUNT,
    "personal_expenses": "Total personal / household expenses for the year, PKR",
    "bank_balance": AMOUNT,
    "vehicles_value": AMOUNT,
    "property_value": AMOUNT,
    "inheritance": AMOUNT,
    "gifts_received": AMOUNT,
    "gifts_given": AMOUNT,
}

TOOLS = [types.Tool(function_declarations=[
    types.FunctionDeclaration(
        name="check_wealth_reconciliation",
        description=("Check the wealth statement adds up BEFORE triggering the automation. IRIS rejects returns where "
                     "income + money received - expenses does not equal the change in net assets. Returns the gap in "
                     "PKR: 0 means it reconciles. If not 0, explain the gap to the user in Urdu and ask which figure "
                     "to correct (usually personal expenses), then check again."),
        parameters=_params(RECON_FIELDS),
    ),
    types.FunctionDeclaration(
        name="trigger_tax_automation_with_user_data",
        description=("Call only after: all answers are collected, check_wealth_reconciliation returned gap 0, and you "
                     "read a short summary back to the user in Urdu and they said yes. Starts the IRIS automation "
                     "and ends the call."),
        parameters=_params(FILING_FIELDS),
    ),
    types.FunctionDeclaration(
        name="trigger_tax_automation_with_prefilled_data",
        description=("DEMO ONLY. Call when the user asks to use the default / pre-filled / saved data (e.g. 'use the "
                     "default data', 'پہلے سے محفوظ معلومات استعمال کریں'). Fills the return with stored demo figures "
                     "and saves it as a draft on IRIS; it never submits."),
    ),
])]

SAY_USER = ("آپ کی تمام معلومات جمع ہو گئی ہیں۔ اب ہم FBR پورٹل پر آپ کا ریٹرن تیار کر رہے ہیں۔ لاگ ان کے لیے اسکرین پر "
            "دکھایا گیا کیپچا درج کریں، اور جمع کرانے سے پہلے آپ سے تصدیق لی جائے گی۔ شکریہ!")
SAY_DEMO = "ہم پہلے سے محفوظ معلومات استعمال کر رہے ہیں۔ لاگ ان کے لیے اسکرین پر دکھایا گیا کیپچا درج کریں۔ شکریہ!"


def run_tool(name: str, args: dict) -> tuple[dict, dict | None]:
    """Run one tool call. Returns (response for Gemini, tax_data to file or None)."""
    args = args or {}
    if name == "check_wealth_reconciliation":
        data = structure_tax_data({
            "salary_pay": args.get("salary_total"),
            "other_assets_value": args.get("assets_total"),
            "liabilities_amount": args.get("liabilities_amount"),
            "previous_year_net_assets": args.get("previous_year_net_assets"),
            "foreign_remittance_amount": args.get("foreign_remittance_amount"),
            "family_contribution_to_expenses": args.get("family_contribution_to_expenses"),
            "gifts_received": args.get("inheritance_and_gifts_received"),
            "personal_expenses": args.get("personal_expenses"),
            "gifts_given": args.get("gifts_given"),
        })
        gap = reconciliation_gap(data)
        if gap == 0:
            return {"reconciled": True, "gap": 0}, None
        hint = ("unexplained money: income exceeds expenses plus asset growth; personal expenses may be too low"
                if gap > 0 else "assets grew more than the money available; an income or receipt may be missing")
        return {"reconciled": False, "gap": gap, "hint": hint}, None
    if name == "trigger_tax_automation_with_user_data":
        tax_data = structure_tax_data(args, demo=False)
        return {"status": "automation_triggered", "say": SAY_USER}, tax_data
    if name == "trigger_tax_automation_with_prefilled_data":
        tax_data = structure_tax_data(json.loads(DEMO_DATA.read_text(encoding="utf-8")), demo=True)
        return {"status": "automation_triggered", "say": SAY_DEMO}, tax_data
    return {"error": f"unknown tool {name}"}, None
