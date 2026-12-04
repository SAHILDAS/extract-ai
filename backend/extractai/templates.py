"""Synthetic examples and reusable initial configurations."""

from .domain import BusinessRule, Condition, FieldSpec, SchemaSpec


def field(
    name,
    kind="string",
    *,
    label="",
    required=False,
    aliases=(),
    ner=None,
    allowed=(),
    minimum=None,
):
    return FieldSpec(
        name=name,
        type=kind,
        label=label or name.replace("_", " ").title(),
        required=required,
        aliases=list(aliases),
        ner=ner,
        allowed=list(allowed),
        minimum=minimum,
    )


TEMPLATES = {
    "contact": SchemaSpec(
        name="Contact information",
        fields=[
            field(
                "full_name", required=True, aliases=("Name", "Contact"), ner="PERSON"
            ),
            field("email", "email", required=True, aliases=("Email address",)),
            field("phone", "phone", aliases=("Phone number", "Mobile")),
            field("organization", aliases=("Company",), ner="ORG"),
            field("designation", aliases=("Title", "Role"), ner="WORK_OF_ART"),
            field("city", ner="GPE"),
            field("country", ner="GPE"),
        ],
    ),
    "invoice": SchemaSpec(
        name="Invoice information",
        fields=[
            field("invoice_number", required=True, aliases=("Invoice #", "Invoice ID")),
            field("invoice_date", "date", required=True, ner="DATE"),
            field("supplier_name", aliases=("Supplier", "Vendor"), ner="ORG"),
            field("customer_name", aliases=("Customer", "Bill to"), ner="ORG"),
            field("currency", "currency", required=True),
            field("subtotal", "number", minimum=0),
            field("tax_amount", "number", aliases=("Tax",), minimum=0),
            field(
                "total_amount",
                "number",
                required=True,
                aliases=("Total", "Amount due"),
                minimum=0,
            ),
            field("payment_due_date", "date", aliases=("Due date",), ner="DATE"),
            field("line_items", "items", aliases=("Items",)),
        ],
        rules=[
            BusinessRule(kind="sum", fields=["total_amount", "subtotal", "tax_amount"]),
            BusinessRule(kind="lte", fields=["invoice_date", "payment_due_date"]),
        ],
    ),
    "employment": SchemaSpec(
        name="Employment information",
        fields=[
            field(
                "employee_name",
                required=True,
                aliases=("Employee", "Name"),
                ner="PERSON",
            ),
            field("employee_id", required=True, aliases=("Employee reference",)),
            field("employer_name", aliases=("Employer", "Company"), ner="ORG"),
            field("designation", aliases=("Title", "Role")),
            field("joining_date", "date", aliases=("Start date",), ner="DATE"),
            field(
                "employment_type",
                "enum",
                allowed=("FULL_TIME", "PART_TIME", "CONTRACT"),
            ),
            field(
                "monthly_gross_salary", "number", aliases=("Gross salary",), minimum=0
            ),
            field("monthly_net_salary", "number", aliases=("Net salary",), minimum=0),
            field("currency", "currency"),
            field("contract_end_date", "date", aliases=("End date",), ner="DATE"),
        ],
        conditions=[
            Condition(
                target="contract_end_date",
                field="employment_type",
                op="equals",
                value="CONTRACT",
            )
        ],
        rules=[
            BusinessRule(
                kind="lte", fields=["monthly_net_salary", "monthly_gross_salary"]
            ),
            BusinessRule(kind="lte", fields=["joining_date", "contract_end_date"]),
        ],
    ),
}

SAMPLES = {
    "contact": "Name: Mira Example\nEmail: mira@example.test\nPhone: +1 (202) 555-0148\nOrganization: Aster Demo Studio\nTitle: Operations Lead\nCity: Pune\nCountry: India",
    "invoice": "Invoice number: SYN-2026-014\nInvoice date: 15 March 2026\nSupplier: Aster Demo Studio\nCustomer: Blackbird Sample Labs\nCurrency: INR\nSubtotal: ₹5,000\nTax: ₹900\nTotal: ₹5,900\nDue date: 30 March 2026\nItems: Workshop | 1 | 5000",
    "employment": "Employee: Mira Example\nEmployee ID: SYN-E-317\nEmployer: Blackbird Sample Labs\nTitle: Analyst\nStart date: 15 March 2026\nEmployment type: Contract\nGross salary: ₹85,000\nNet salary: ₹72,000\nCurrency: INR\nEnd date: 15 September 2026",
}
