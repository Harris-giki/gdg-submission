// Tax answers collected by the voice agent, shaped like the sections of the IRIS 114(1) return.
// Mirrors structure_tax_data() in backend/src/agent_utils/automation_trigger.py.
export interface TaxData {
  schema_version?: number;
  demo?: boolean;
  tax_resident?: boolean;
  income_sources?: string[];
  salary?: {
    pay?: number;
    allowances?: number;
    arrears?: number;
    reimbursement?: number;
    perquisites?: number;
    termination_benefits?: number;
    exempt?: number;
    tax_deducted?: number;
  };
  deductions?: {
    zakat?: number;
    education_expenses?: number;
    children_count?: number;
  };
  assets?: {
    cash_in_hand?: number;
    household_effects?: number;
    personal_items?: number;
    other_assets?: number;
    other_assets_description?: string;
  };
  liabilities?: { amount?: number; description?: string };
  previous_net_assets?: number;
  inflows?: {
    foreign_remittance?: {
      amount?: number;
      sender_name?: string;
      relation?: string;
      country?: string;
    };
    family_contribution?: number;
  };
  outflows?: { personal_expenses?: number };
  manual_items?: Record<string, number>;
}

// Same figures as backend/src/agent_utils/tax_filing_data.json (the voice agent's demo data)
export const DEMO_TAX_DATA: TaxData = {
  schema_version: 2,
  demo: true,
  tax_resident: true,
  income_sources: ["salary"],
  salary: {
    pay: 505688,
    allowances: 0,
    arrears: 0,
    reimbursement: 0,
    perquisites: 0,
    termination_benefits: 0,
    exempt: 0,
    tax_deducted: 519,
  },
  deductions: { zakat: 0, education_expenses: 0, children_count: 0 },
  assets: {
    cash_in_hand: 50000,
    household_effects: 150000,
    personal_items: 100000,
    other_assets: 0,
    other_assets_description: "",
  },
  liabilities: { amount: 0, description: "" },
  previous_net_assets: 100000,
  inflows: {
    foreign_remittance: {
      amount: 0,
      sender_name: "",
      relation: "",
      country: "",
    },
    family_contribution: 0,
  },
  outflows: { personal_expenses: 305688 },
  manual_items: {
    bank_balance: 0,
    vehicles_value: 0,
    property_value: 0,
    inheritance: 0,
    gifts_received: 0,
    gifts_given: 0,
  },
};

export const salaryTotal = (t: TaxData): number =>
  [
    "pay",
    "allowances",
    "arrears",
    "reimbursement",
    "perquisites",
    "termination_benefits",
  ].reduce(
    (sum, k) =>
      sum + Number(t.salary?.[k as keyof NonNullable<TaxData["salary"]>] || 0),
    0,
  );
