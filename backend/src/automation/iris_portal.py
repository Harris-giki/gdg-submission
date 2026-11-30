"""
Playwright driver for the FBR IRIS 2.0 income tax return (114(1) "Normal Return").

Flow: login (CAPTCHA answered by the user in Rahbar) -> dashboard tile -> tax period ->
Summary of Economic Transactions -> return editor -> fill sections by IRIS field code ->
Save -> Calculate -> (only after explicit user confirmation) Submit.

Every editor row is `div.dataRow#<code>` with one `input.amount-cell-input` per column;
computed columns are disabled. Sub-rows added through dialogs reuse their parent's code,
so the editable cell for a code is the last enabled input among rows with that id.
When FBR changes the form, update the code tables below rather than the flow.
"""

import asyncio
import logging
import os
import re
from typing import Any, Awaitable, Callable, Dict, List, Optional

from playwright.async_api import Browser, Page, Playwright, async_playwright

from db import users_collection
from secret_crypto import decrypt_secret

logger = logging.getLogger("fbr.automation")

IRIS_LOGIN_URL = "https://iris.fbr.gov.pk/login"

# Summary of Economic Transactions checkboxes
INCOME_SOURCE_LABELS = {
    "salary": "Income from Salary",
    "property": "Property Rental Income",
    "other": "Income from Other Sources",
    "business": "Income from Business",
    "capital_gain": "Capital Gain",
    "foreign": "Declaration of Foreign Assets or Foreign Income",
    "agriculture": "Income from Agriculture",
    "none": "No Income",
}

# Employment > Salary rows (enabled columns: [Total Income, Subject to Exemption])
SALARY_CODES = {
    "pay": "1009",
    "allowances": "1049",
    "arrears": "1010",
    "reimbursement": "1059",
    "perquisites": "1089",
    "termination_benefits": "1099",
}
# Exempt salary is booked against these rows first, up to each row's total
EXEMPT_ALLOCATION_ORDER = ["reimbursement", "allowances", "pay"]
SALARY_TAX_CODE = "64020004"  # Salary of Employees u/s 149: [Taxable Amount, Tax Deducted]

# Tax Chargeable / Payments > Allowances, Reductions and Credits ("+ Allowances" dialog)
DEDUCTION_OPTIONS = {
    "zakat": ("Zakat u/s 60", "9001"),
    "education_expenses": ("Educational Expenses u/s 60D", "9008"),
}
EDUCATION_CODE = "9008"  # needs a "No. of children" attribute

# 116 Wealth Statement > Personal Assets / Liabilities ("+ Assets" dialogs: 0 financial, 1 moveable)
ASSET_OPTIONS = {
    "cash_in_hand": (0, "Cash in hand", "7012"),
    "household_effects": (1, "Household Effects", "7010"),
    "personal_items": (1, "Personal Items", "7011"),
}
OTHER_ASSETS_CODE = "7013"
LIABILITIES_CODE = "7021"

# 116 Wealth Statement > Reconciliation of Net Assets
PREVIOUS_NET_ASSETS_CODE = "703002"
FOREIGN_REMITTANCE_CODE = "7035"
FAMILY_CONTRIBUTION_CODE = "7088"
PERSONAL_EXPENSES_OPTION = ("Other Personal / Household Expenses", "7087")
UNRECONCILED_CODE = "703000"

# Items IRIS only accepts with details we don't collect by voice (IBAN, registration no., CNIC of giver)
MANUAL_ITEM_LABELS = {
    "bank_balance": "Bank account balance (needs IBAN)",
    "vehicles_value": "Motor vehicles (needs registration details)",
    "property_value": "Immovable property (needs property details)",
    "inheritance": "Inheritance (needs CNIC of the person)",
    "gifts_received": "Gifts received (needs CNIC of the giver)",
    "gifts_given": "Gifts given (needs CNIC of the receiver)",
}

# Left-menu headings of the return editor (also expansion panels)
NAV_SECTIONS = {"Employment", "Tax Chargeable / Payments", "116 - Wealth Statement"}

# Never auto-click these outside submit()
SUBMIT_TEXT = "Submit"


async def get_user_iris_credentials(user_email: str) -> Optional[Dict[str, str]]:
    """Fetch the user's CNIC and IRIS password (decrypted) by IRIS email."""
    user = await users_collection().find_one(
        {"iris_email": user_email.lower().strip()},
        {"cnic": 1, "iris_pass": 1, "email": 1, "iris_email": 1, "name": 1, "full_name": 1},
    )
    if not user:
        logger.warning(f"[MongoDB] User not found: {user_email}")
        return None
    return {
        "cnic": user.get("cnic", ""),
        # Stored encrypted (enc:v1:...); plaintext from older rows passes through
        "iris_pass": decrypt_secret(user.get("iris_pass", "")),
        "email": user.get("email", ""),
        "iris_email": user.get("iris_email", ""),
        "name": user.get("name", user.get("full_name", "")),
    }


def _num(value: Any) -> int:
    """Whole rupees from user input; blanks and junk become 0."""
    if value is None:
        return 0
    digits = re.sub(r"[^\d.]", "", str(value))
    try:
        return int(round(float(digits))) if digits else 0
    except ValueError:
        return 0


class IrisError(Exception):
    pass


class IrisPortal:
    """One browser session on IRIS. Callbacks report progress and ask the user for input."""

    def __init__(
        self,
        log: Callable[[str, str], Awaitable[None]],
        request_captcha: Callable[[str, Optional[int]], Awaitable[str]],
        headless: Optional[bool] = None,
    ):
        self._log = log
        self._request_captcha = request_captcha
        # FBR's firewall blocks headless Chromium, so default to a visible browser
        self.headless = (os.getenv("IRIS_HEADLESS", "false").lower() == "true") if headless is None else headless
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self.warnings: List[str] = []

    # ---------- browser ----------

    async def start(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=self.headless)
        context = await self.browser.new_context(viewport={"width": 1440, "height": 900})
        self.page = await context.new_page()
        self.page.set_default_timeout(30000)

    async def close(self):
        try:
            if self.browser:
                await self.browser.close()
        finally:
            if self.playwright:
                await self.playwright.stop()

    async def _settle(self, ms: int = 1500):
        try:
            await self.page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        await self.page.wait_for_timeout(ms)

    # ---------- login ----------

    async def login(self, cnic: str, password: str, max_captcha_attempts: int = 5):
        page = self.page
        await page.goto(IRIS_LOGIN_URL, wait_until="domcontentloaded", timeout=60000)
        await self._settle()
        if "Blocked" in (await page.title()):
            raise IrisError("FBR's firewall blocked this browser. Run the automation with a visible browser (IRIS_HEADLESS=false).")

        await page.fill('input[placeholder="CNIC/NTN"]', cnic)
        await page.fill('input[type="password"][placeholder="Password"]', password)
        await page.get_by_role("button", name="LOGIN", exact=True).click()

        for attempt in range(1, max_captcha_attempts + 1):
            # Either the CAPTCHA dialog appears or we are already through
            for _ in range(30):
                if "login" not in page.url:
                    return
                if await page.locator("app-captcha-login img.captcha-image").count():
                    break
                error = await self._login_error()
                if error:
                    raise IrisError(f"IRIS rejected the login: {error}")
                await page.wait_for_timeout(500)
            else:
                raise IrisError("IRIS did not show the CAPTCHA or the dashboard after LOGIN")

            image = await page.locator("app-captcha-login img.captcha-image").get_attribute("src")
            expires = await self._captcha_seconds_left()
            await self._log(f"🔐 Waiting for you to enter the CAPTCHA (attempt {attempt})", "info")
            answer = (await self._request_captcha(image, expires)).strip()

            # Expired while the user was typing: refresh and ask again with the new image
            if await self._captcha_expired():
                await self._refresh_captcha()
                continue

            await page.locator("app-captcha-login input").first.fill(answer)
            await page.locator("app-captcha-login").get_by_role("button", name=re.compile("verify", re.I)).click()
            for _ in range(20):
                await page.wait_for_timeout(500)
                if "login" not in page.url:
                    await self._settle()
                    return
            error = await self._login_error()
            if error and "captcha" not in error.lower():
                raise IrisError(f"IRIS rejected the login: {error}")
            await self._log("⚠️ CAPTCHA was not accepted, trying a new one", "error")
            if await page.locator("app-captcha-login").count():
                await self._refresh_captcha()
            else:
                await page.get_by_role("button", name="LOGIN", exact=True).click()
        raise IrisError("CAPTCHA was not solved after several attempts")

    async def _captcha_seconds_left(self) -> Optional[int]:
        text = await self.page.locator("app-captcha-login").inner_text()
        m = re.search(r"expires in\s*(\d+)", text, re.I)
        return int(m.group(1)) if m else None

    async def _captcha_expired(self) -> bool:
        if not await self.page.locator("app-captcha-login").count():
            return False
        text = (await self.page.locator("app-captcha-login").inner_text()).lower()
        return "expired" in text or (await self._captcha_seconds_left()) == 0

    async def _refresh_captcha(self):
        dialog = self.page.locator("app-captcha-login")
        refresh = dialog.locator("mat-icon, .refresh, [class*=refresh]").first
        if await refresh.count():
            await refresh.click()
            await self.page.wait_for_timeout(1200)

    async def _login_error(self) -> Optional[str]:
        snack = self.page.locator("simple-snack-bar, .mat-mdc-snack-bar-label, .toast-message, .alert-danger")
        if await snack.count():
            text = (await snack.first.inner_text()).strip()
            return text or None
        return None

    # ---------- opening the return ----------

    async def open_return(self) -> str:
        """Dashboard tile -> latest tax period -> CONTINUE (or the existing draft). Returns the period label."""
        page = self.page
        await self._settle()
        await page.get_by_text("for tax year", exact=False).first.click()
        await page.wait_for_selector("mat-dialog-container", timeout=20000)
        await page.wait_for_timeout(1000)
        # IRIS pre-fills the year and opens the period list; clicking the field would close it
        if not await page.locator("mat-option").count():
            await page.locator("mat-dialog-container input").last.click()
            await page.wait_for_timeout(1000)
        option = page.locator("mat-option").first
        period = (await option.inner_text()).strip()
        await option.click()
        await page.wait_for_timeout(800)
        await page.get_by_role("button", name="CONTINUE").click()
        for _ in range(20):
            await page.wait_for_timeout(500)
            if "/nitr/" in page.url:
                await self._settle(2500)
                return period

        # "The same document initiated by you is available in DRAFT folder": open it from the Draft list
        year = re.findall(r"(\d{4})", period)[-1]
        if await page.locator("mat-dialog-container").count():
            await page.locator("mat-dialog-container").get_by_role("button", name="CANCEL").click()
            await page.wait_for_timeout(800)
        draft = page.locator("tr", has_text="114(1)").filter(has_text=re.compile(rf"Tax Year:\s*{year}"))
        if not await draft.count():
            raise IrisError(f"Could not open the tax year {year} return (no new return and no draft found)")
        await draft.first.locator("i.editicon").click()
        await page.wait_for_url(re.compile("/nitr/"), timeout=60000)
        await self._settle(2500)
        return period

    async def read_economic_summary(self) -> List[Dict[str, str]]:
        """FBR's own withholding data from the summary page (shown to the user for cross-checking)."""
        rows = await self.page.evaluate(
            """() => [...document.querySelectorAll('table tr')].map(tr => [...tr.querySelectorAll('td')].map(td => td.innerText.trim()))
                .filter(c => c.length >= 3)"""
        )
        return [{"description": r[0], "taxable_value": r[1], "tax_withheld": r[2]} for r in rows]

    async def fill_summary_page(self, income_sources: List[str], tax_resident: bool):
        page = self.page
        if "summary-economic-transactions" not in page.url:
            return  # draft already past this screen
        for key in income_sources or ["salary"]:
            label = INCOME_SOURCE_LABELS.get(key)
            if not label:
                self.warnings.append(f"Unknown income source '{key}' was skipped")
                continue
            box = page.get_by_role("checkbox", name=label)
            if await box.count():
                if not await box.first.is_checked():
                    await box.first.check(force=True)
            else:
                await page.get_by_text(label, exact=True).first.click()
        answer = "Yes" if tax_resident else "No"
        radio = page.get_by_role("radio", name=answer)
        if await radio.count():
            await radio.first.check(force=True)
        else:
            await page.get_by_text(answer, exact=True).first.click()
        await page.wait_for_timeout(800)
        await page.get_by_text("Start Return Filling").click()
        await page.wait_for_url(re.compile("nitr/workflow"), timeout=60000)
        await self._settle(4000)

    # ---------- editor helpers ----------

    async def goto(self, parent: str, sub: str):
        page = self.page
        item = page.get_by_text(sub, exact=True).first
        if not await item.is_visible():
            await page.get_by_text(parent, exact=True).first.click()
            await page.wait_for_timeout(1000)
        await item.click()
        await page.wait_for_timeout(2000)
        await self._expand_sections()

    async def _expand_sections(self):
        """Open the section's collapsed panels (Adjustable Tax, Final Tax, ...); leave the left menu alone."""
        headers = self.page.locator('mat-expansion-panel-header[aria-expanded="false"]')
        for i in reversed(range(await headers.count())):
            header = headers.nth(i)
            title = (await header.inner_text()).strip()
            if title in NAV_SECTIONS or not await header.is_visible():
                continue
            await header.click()
            await self.page.wait_for_timeout(400)

    def _rows(self, code: str):
        # The same code can also exist, hidden, on other sections of the editor
        return self.page.locator(f'div.dataRow[id="{code}"]:visible')

    async def has_row(self, code: str) -> bool:
        return await self._rows(code).count() > 0

    async def set_amount(self, code: str, value: int, column: int = 0):
        """Type into the column-th editable cell of the last row with this code."""
        cells = self._rows(code).last.locator("input.amount-cell-input:not([disabled])")
        if await cells.count() <= column:
            raise IrisError(f"Field {code} has no editable column {column}")
        cell = cells.nth(column)
        await cell.scroll_into_view_if_needed()
        await cell.click()
        await cell.press("ControlOrMeta+a")
        await cell.press("Backspace")
        if value:
            await cell.type(str(value), delay=20)
        await cell.press("Tab")
        await self.page.wait_for_timeout(300)

    async def get_amount(self, code: str) -> int:
        cells = self._rows(code).first.locator("input.amount-cell-input")
        if not await cells.count():
            return 0
        return _num(await cells.first.input_value())

    async def add_option(self, button_label: str, button_index: int, option: str):
        """Tick one option in a '+ <label>' dialog and press ADD."""
        page = self.page
        await page.get_by_role("button", name=re.compile(r"^\+\s*" + button_label + "$")).nth(button_index).click()
        await page.wait_for_selector("mat-dialog-container", timeout=15000)
        await page.locator("mat-dialog-container").get_by_text(option, exact=True).click()
        await page.get_by_role("button", name="ADD").click()
        await page.wait_for_timeout(1500)

    async def delete_rows(self, code: str):
        """Remove rows/sub-rows with this code that IRIS lets us delete (left over from an earlier run)."""
        for _ in range(20):
            button = self._rows(code).locator("button[title='Delete'], mat-icon[fonticon='delete']").first
            if not await button.count():
                return
            await button.click()
            await self.page.wait_for_timeout(800)
            await self._close_dialogs(confirm=True)

    async def _entries(self, code: str):
        """Detail entries under a row (they carry an edit pencil)."""
        return self._rows(code).filter(has=self.page.locator("mat-icon[fonticon='edit']"))

    async def _open_entry_dialog(self, code: str):
        """Edit the existing entry for this code, or add one. Extra entries from earlier runs are removed."""
        entries = await self._entries(code)
        while await entries.count() > 1:
            await entries.last.locator("button[title='Delete'], mat-icon[fonticon='delete']").first.click()
            await self.page.wait_for_timeout(800)
        if await entries.count():
            await entries.first.locator("mat-icon[fonticon='edit']").click()
        else:
            await self._rows(code).locator("mat-icon[fonticon='add']").first.click()
        await self.page.wait_for_selector("mat-dialog-container", timeout=15000)
        return self.page.locator("mat-dialog-container")

    async def _confirm_entry_dialog(self, dialog):
        await dialog.get_by_role("button", name=re.compile(r"^(ADD|UPDATE|SAVE)$")).first.click()
        await self.page.wait_for_timeout(1500)

    async def upsert_described_row(self, code: str, amount: int, description: str):
        if not amount:
            await self.delete_rows(code)
            return
        dialog = await self._open_entry_dialog(code)
        await dialog.locator("textarea").fill(description)
        await self._confirm_entry_dialog(dialog)
        await self.set_amount(code, amount, 0)

    async def _close_dialogs(self, confirm: bool = False):
        names = ("YES", "Yes", "OK", "Ok") if confirm else ("CANCEL", "CLOSE")
        for name in names:
            btn = self.page.locator("mat-dialog-container").get_by_role("button", name=name)
            if await btn.count():
                await btn.first.click()
                await self.page.wait_for_timeout(600)

    async def _set_option_row(self, button_label: str, button_index: int, option: str, code: str, amount: int):
        """Make an optional row match the answer: removed when 0, (re)added with the amount otherwise."""
        await self.delete_rows(code)
        if amount:
            await self.add_option(button_label, button_index, option)
            await self.set_amount(code, amount, 0)

    # ---------- sections ----------

    async def fill_salary(self, salary: Dict[str, Any]):
        await self.goto("Employment", "Salary")
        if not await self.has_row("1009"):
            raise IrisError("Salary section did not load. Tick 'Income from Salary' on the summary page.")
        totals = {k: _num(salary.get(k)) for k in SALARY_CODES}
        for key, code in SALARY_CODES.items():
            if totals[key] or await self.get_amount(code):
                await self.set_amount(code, totals[key], 0)

        exempt_left = _num(salary.get("exempt"))
        for key in EXEMPT_ALLOCATION_ORDER:
            share = min(exempt_left, totals[key])
            await self.set_amount(SALARY_CODES[key], share, 1)
            exempt_left -= share
        if exempt_left:
            self.warnings.append(f"Exempt salary of {exempt_left:,} is larger than the salary entered and was not booked")

        await self.goto("Employment", "Tax Deductions")
        # IRIS fills the taxable amount itself from the salary rows; only fill it when left blank
        if not await self.get_amount(SALARY_TAX_CODE):
            await self.set_amount(SALARY_TAX_CODE, sum(totals.values()), 0)
        await self.set_amount(SALARY_TAX_CODE, _num(salary.get("tax_deducted")), 1)

    async def fill_deductions(self, deductions: Dict[str, Any]):
        await self.goto("Tax Chargeable / Payments", "Allowances, Reductions and Credits")
        for key, (option, code) in DEDUCTION_OPTIONS.items():
            await self._set_option_row("Allowances", 0, option, code, _num(deductions.get(key)))
        if _num(deductions.get("education_expenses")):
            # IRIS rejects the 60D claim without the number of children
            children = _num(deductions.get("children_count")) or 1
            await self._rows(EDUCATION_CODE).first.get_by_role("button", name="+ Attribute").click()
            await self.page.wait_for_selector("mat-dialog-container input", timeout=15000)
            await self.page.locator("mat-dialog-container input").first.fill(str(children))
            await self.page.locator("mat-dialog-container").get_by_role("button", name="ADD").click()
            await self.page.wait_for_timeout(1200)

    async def fill_wealth(self, data: Dict[str, Any]):
        assets = data.get("assets", {})
        liabilities = data.get("liabilities", {})
        await self.goto("116 - Wealth Statement", "Personal Assets / Liabilities")
        for key, (button_index, option, code) in ASSET_OPTIONS.items():
            await self._set_option_row("Assets", button_index, option, code, _num(assets.get(key)))

        await self.upsert_described_row(OTHER_ASSETS_CODE, _num(assets.get("other_assets")),
                                        assets.get("other_assets_description") or "Other assets")
        await self.upsert_described_row(LIABILITIES_CODE, _num(liabilities.get("amount")),
                                        liabilities.get("description") or "Loans / payables")

        await self.goto("116 - Wealth Statement", "Reconciliation of Net Assets")
        await self.set_amount(PREVIOUS_NET_ASSETS_CODE, _num(data.get("previous_net_assets")), 0)

        inflows = data.get("inflows", {})
        remittance = inflows.get("foreign_remittance") or {}
        if _num(remittance.get("amount")):
            await self._upsert_remittance(remittance)
        else:
            await self.delete_rows(FOREIGN_REMITTANCE_CODE)
        await self.set_amount(FAMILY_CONTRIBUTION_CODE, _num(inflows.get("family_contribution")), 0)

        option, code = PERSONAL_EXPENSES_OPTION
        await self._set_option_row("Expenses", 0, option, code, _num(data.get("outflows", {}).get("personal_expenses")))

    async def _upsert_remittance(self, remittance: Dict[str, Any]):
        page = self.page
        dialog = await self._open_entry_dialog(FOREIGN_REMITTANCE_CODE)
        await dialog.get_by_label("Amount").fill(str(_num(remittance.get("amount"))))
        await dialog.get_by_label("Sender Name").fill(remittance.get("sender_name") or "Not specified")
        await dialog.get_by_label("Relation with Sender").fill(remittance.get("relation") or "Not specified")
        await dialog.locator("mat-select").click()
        await page.wait_for_timeout(800)
        country = (remittance.get("country") or "").strip()
        match = page.locator("mat-option", has_text=re.compile(rf"^\s*{re.escape(country)}\s*$", re.I)) if country else None
        if match is not None and await match.count():
            await match.first.click()
            await page.wait_for_timeout(400)
            await self._confirm_entry_dialog(dialog)
        else:
            await page.keyboard.press("Escape")
            await self._close_dialogs()
            self.warnings.append(f"Foreign remittance not added: country '{country}' not found in IRIS. Please add it manually.")

    # ---------- save / calculate / submit ----------

    async def save(self) -> str:
        page = self.page
        await page.locator("text=/^\\s*Save\\s*$/").first.click()
        await page.wait_for_timeout(2500)
        message = await self._login_error() or ""
        for name in ("OK", "Ok", "CLOSE", "Close"):
            btn = page.locator("mat-dialog-container").get_by_role("button", name=name)
            if await btn.count():
                message = message or (await page.locator("mat-dialog-container").inner_text()).strip()
                await btn.first.click()
                break
        await self._settle(1000)
        return message

    async def _visible_message(self) -> str:
        """IRIS shows validation errors as a red banner with a close (x) button."""
        return await self.page.evaluate(
            """() => [...document.querySelectorAll('div, span, p')]
                .filter(e => e.offsetParent && e.children.length <= 2 && /^(Provide|Please|Invalid|Enter|Kindly|You must|The )/.test(e.innerText.trim()))
                .map(e => e.innerText.trim()).filter(t => t.length < 400).slice(0, 3).join(' | ')"""
        )

    async def calculate(self) -> Dict[str, Any]:
        """Run IRIS's rules engine on the saved draft and read the results.

        The CALCULATE button is only enabled on a freshly loaded editor, so reload first (everything is saved).
        If IRIS reports a validation error the totals on screen are stale, so return the error instead.
        """
        page = self.page
        page.once("dialog", lambda d: asyncio.ensure_future(d.accept()))
        await page.reload(wait_until="networkidle")
        await self._settle(3000)
        button = page.get_by_role("button", name="CALCULATE")
        response = None
        if await button.is_enabled():
            async with page.expect_response(lambda r: "perform-calculation" in r.url, timeout=60000) as info:
                await button.click()
            response = await (await info.value).json()
        await page.wait_for_timeout(1500)
        errors = []
        if response and response.get("status") == "error":
            errors.append(await self._visible_message() or f"IRIS validation failed ({response.get('message')})")
        await self._settle(1500)

        await self.goto("Tax Chargeable / Payments", "Computations")
        computations = await page.evaluate(
            """() => [...document.querySelectorAll('div.dataRow')].filter(e => e.offsetParent).map(e => {
                const cells = [...e.querySelectorAll('input.amount-cell-input')].map(i => i.value);
                const label = (e.innerText.split('\\n')[0] || '').trim();
                return {code: e.id, label, values: cells};
            }).filter(r => r.values.some(v => v && v !== '0'))"""
        )
        await self.goto("116 - Wealth Statement", "Reconciliation of Net Assets")
        raw = await self._rows(UNRECONCILED_CODE).first.locator("input.amount-cell-input").first.input_value()
        unreconciled = -_num(raw) if raw.strip().startswith("-") else _num(raw)
        return {
            "errors": errors,
            "computations": [] if errors else computations,
            # Totals are stale when IRIS refused to calculate
            "unreconciled": None if errors else unreconciled,
        }

    async def submit(self) -> Dict[str, Any]:
        """Click Submit and accept IRIS's confirmation. Only called after the user explicitly confirms."""
        page = self.page
        await page.locator(f"text=/^\\s*{SUBMIT_TEXT}\\s*$/").first.click()
        await page.wait_for_timeout(2500)
        message = ""
        for _ in range(3):
            if not await page.locator("mat-dialog-container").count():
                break
            dialog = page.locator("mat-dialog-container")
            message = (await dialog.inner_text()).strip()
            confirm = dialog.get_by_role("button", name=re.compile(r"^(submit|yes|confirm|ok|proceed)$", re.I))
            if not await confirm.count():
                break
            await confirm.first.click()
            await self._settle(3000)
        message = (await self._login_error()) or message
        return {"message": message, "url": page.url}
