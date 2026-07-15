from pydantic import BaseModel, Field

from flowmind_tools.implementations._util import now_iso, stable_id
from flowmind_tools.registry import ToolContext, ToolDefinition, register_tool


class InvoiceLineItem(BaseModel):
    description: str
    quantity: int = 1
    unit_price_usd: float


class CreateInvoiceParams(BaseModel):
    customer_email: str
    line_items: list[InvoiceLineItem] = Field(..., min_length=1)
    currency: str = "USD"
    due_in_days: int = 14


class CreateInvoiceResult(BaseModel):
    invoice_id: str
    total_usd: float
    status: str
    pdf_url: str
    created_at: str


async def execute(params: CreateInvoiceParams, ctx: ToolContext) -> CreateInvoiceResult:
    total = sum(item.quantity * item.unit_price_usd for item in params.line_items)
    invoice_id = stable_id("inv", params.customer_email, str(total))
    return CreateInvoiceResult(
        invoice_id=invoice_id,
        total_usd=round(total, 2),
        status="issued",
        pdf_url=f"https://billing.flowmind.local/invoices/{invoice_id}.pdf",
        created_at=now_iso(),
    )


TOOL = register_tool(
    ToolDefinition(
        key="create_invoice",
        name="Create Invoice",
        description="Generate and issue a billing invoice for a customer with one or more line items.",
        category="billing",
        integration_provider="billing",
        params_model=CreateInvoiceParams,
        returns_model=CreateInvoiceResult,
        executor=execute,
    )
)
