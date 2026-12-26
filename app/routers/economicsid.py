"""EconomicsID: deterministic farm-economics engine.

All calculations use user-supplied inputs or verified reference data. The engine
never fabricates commodity prices, yields, costs, or forecasts.
"""
import os
import uuid
import secrets
from datetime import date, datetime, timezone
from typing import Optional, List, Literal

from fastapi import APIRouter, Header, HTTPException, Query
from pydantic import BaseModel, Field, model_validator

from app.services.auth import verify_supabase_token

router = APIRouter(prefix="/economicsid", tags=["EconomicsID"])
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
METHODOLOGY_VERSION = "economicsid-1.0.0"


def db():
    if not SUPABASE_SERVICE_KEY:
        raise HTTPException(503, "EconomicsID database service is not configured")
    try:
        from supabase import create_client
    except ImportError as exc:
        raise HTTPException(503, "Supabase client dependency is unavailable") from exc
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)


def current_user(authorization: Optional[str]) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        claims = verify_supabase_token(authorization.split(" ", 1)[1])
        if not claims.get("sub"):
            raise ValueError("Token has no subject")
        return claims
    except Exception:
        raise HTTPException(401, "Invalid or expired session")


class CostLine(BaseModel):
    category: Literal["seed", "fertilizer", "chemicals", "labour", "machinery",
                      "irrigation", "land", "transport", "storage", "finance",
                      "packaging", "other"]
    item: str = Field(min_length=1, max_length=120)
    quantity: float = Field(gt=0, le=1_000_000_000)
    unit: str = Field(min_length=1, max_length=40)
    unit_cost: float = Field(ge=0, le=1_000_000_000_000)
    cost_behavior: Literal["variable", "fixed"] = "variable"


class EnterpriseAnalysis(BaseModel):
    title: str = Field(default="Farm enterprise analysis", min_length=1, max_length=160)
    commodity_id: Optional[str] = None
    commodity_name: str = Field(min_length=1, max_length=120)
    country: str = Field(default="Nigeria", min_length=2, max_length=80)
    state: Optional[str] = Field(default=None, max_length=80)
    lga: Optional[str] = Field(default=None, max_length=100)
    area: float = Field(gt=0, le=1_000_000)
    area_unit: Literal["hectare", "acre"]
    expected_yield: float = Field(gt=0, le=1_000_000_000)
    yield_unit: str = Field(default="kg", min_length=1, max_length=30)
    expected_price: float = Field(gt=0, le=1_000_000_000_000)
    currency: str = Field(default="NGN", min_length=3, max_length=3)
    selling_unit: str = Field(default="kg", min_length=1, max_length=30)
    costs: List[CostLine] = Field(min_length=1, max_length=100)
    variable_cost_per_unit: float = Field(default=0, ge=0)
    fixed_costs: float = Field(default=0, ge=0)
    discount_rate: Optional[float] = Field(default=None, ge=0, le=1)
    project_years: int = Field(default=1, ge=1, le=30)
    annual_net_cashflows: Optional[List[float]] = None
    notes: Optional[str] = Field(default=None, max_length=2000)
    farm_plan_id: Optional[str] = None

    @model_validator(mode="after")
    def validate_cashflows(self):
        if self.annual_net_cashflows is not None and len(self.annual_net_cashflows) != self.project_years:
            raise ValueError("annual_net_cashflows length must equal project_years")
        if self.yield_unit.strip().lower() != self.selling_unit.strip().lower():
            raise ValueError("expected_yield and selling_unit must use the same unit; convert before analysis")
        if not self.currency.isalpha() or len(self.currency) != 3:
            raise ValueError("currency must be a three-letter ISO-style code, e.g. NGN")
        return self


def npv(rate: float, flows: list[float]) -> float:
    return sum(cf / ((1 + rate) ** year) for year, cf in enumerate(flows, start=1))


def irr_bisection(flows: list[float]) -> Optional[float]:
    # Flow list excludes initial capex. Caller supplies -CAPEX followed by annual cashflows.
    if not flows or not any(x > 0 for x in flows) or not any(x < 0 for x in flows):
        return None
    def f(rate):
        return sum(cf / ((1 + rate) ** i) for i, cf in enumerate(flows))
    lo, hi = -0.9999, 10.0
    flo, fhi = f(lo), f(hi)
    if flo * fhi > 0:
        return None
    for _ in range(180):
        mid = (lo + hi) / 2
        fm = f(mid)
        if abs(fm) < 1e-8:
            return mid
        if flo * fm <= 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2


def calculate(req: EnterpriseAnalysis) -> dict:
    area_ha = req.area if req.area_unit == "hectare" else req.area * 0.4046856422
    direct_costs = [round(c.quantity * c.unit_cost, 2) for c in req.costs]
    variable_itemized = sum(direct_costs[i] for i, line in enumerate(req.costs) if line.cost_behavior == "variable")
    fixed_itemized = sum(direct_costs[i] for i, line in enumerate(req.costs) if line.cost_behavior == "fixed")
    itemized_total = variable_itemized + fixed_itemized
    variable_costs = variable_itemized + (req.variable_cost_per_unit * req.expected_yield)
    fixed_cost_total = fixed_itemized + req.fixed_costs
    total_cost = variable_costs + fixed_cost_total
    revenue = req.expected_yield * req.expected_price
    gross_margin = revenue - variable_costs
    net_profit = revenue - total_cost
    total_cost_per_ha = total_cost / area_ha
    revenue_per_ha = revenue / area_ha
    break_even_yield = total_cost / req.expected_price
    break_even_price = total_cost / req.expected_yield
    roi = (net_profit / total_cost * 100) if total_cost > 0 else None
    margin_pct = (net_profit / revenue * 100) if revenue > 0 else None

    # Investment metrics require explicit annual net cash-flow assumptions.
    # Do not infer cash-flow timing from a one-cycle farm budget.
    cashflows = req.annual_net_cashflows
    initial_investment = total_cost
    npv_value = None
    irr_value = None
    payback_years = None
    if cashflows is not None:
        if req.discount_rate is not None:
            npv_value = -initial_investment + npv(req.discount_rate, cashflows)
        irr_value = irr_bisection([-initial_investment] + cashflows)
        cumulative = 0.0
        for year, flow in enumerate(cashflows, start=1):
            prior = cumulative
            cumulative += flow
            if cumulative >= initial_investment:
                payback_years = (year - 1) + ((initial_investment - prior) / flow if flow > 0 else 0)
                break

    return {
        "currency": req.currency.upper(),
        "area_hectares": round(area_ha, 4),
        "expected_revenue": round(revenue, 2),
        "itemized_costs": round(itemized_total, 2),
        "itemized_variable_costs": round(variable_itemized, 2),
        "itemized_fixed_costs": round(fixed_itemized, 2),
        "fixed_costs": round(fixed_cost_total, 2),
        "variable_costs": round(variable_costs, 2),
        "total_cost": round(total_cost, 2),
        "gross_margin": round(gross_margin, 2),
        "net_profit": round(net_profit, 2),
        "net_margin_percent": round(margin_pct, 2) if margin_pct is not None else None,
        "roi_percent": round(roi, 2) if roi is not None else None,
        "revenue_per_hectare": round(revenue_per_ha, 2),
        "cost_per_hectare": round(total_cost_per_ha, 2),
        "break_even_yield": round(break_even_yield, 2),
        "break_even_yield_unit": req.yield_unit,
        "break_even_price": round(break_even_price, 2),
        "break_even_price_unit": f"{req.currency.upper()}/{req.selling_unit}",
        "surplus_yield": round(req.expected_yield - break_even_yield, 2),
        "npv": round(npv_value, 2) if npv_value is not None else None,
        "irr_percent": round(irr_value * 100, 2) if irr_value is not None else None,
        "payback_period_years": round(payback_years, 2) if payback_years is not None else None,
        "cashflows": cashflows,
        "cost_breakdown": [
            {"category": c.category, "item": c.item, "quantity": c.quantity,
             "unit": c.unit, "unit_cost": c.unit_cost, "cost_behavior": c.cost_behavior,
             "total": direct_costs[i]}
            for i, c in enumerate(req.costs)
        ],
        "assumptions": {
            "yield_is_total_for_entered_area": True,
            "prices_and_costs_are_user_supplied": True,
            "no_currency_conversion_performed": True,
            "fixed_costs_are_total_project_costs": True,
            "variable_cost_is_per_yield_unit": True,
            "gross_margin_deducts_variable_costs_only": True,
            "discount_rate_is_annual_decimal": req.discount_rate,
        },
        "limitations": [
            "This is a deterministic budget model, not a guaranteed forecast.",
            "Yield, price, unit, and cost inputs must use compatible units.",
            "No market price was inferred or generated.",
            "Taxes, depreciation, working-capital timing and financing structure are excluded unless entered as costs/cash flows.",
        ],
    }


@router.get("/health")
async def economicsid_health():
    return {"ok": True, "module": "EconomicsID", "methodology_version": METHODOLOGY_VERSION}


@router.get("/commodities")
async def list_commodities(authorization: str = Header(None)):
    current_user(authorization)
    try:
        rows = db().table("economicsid_commodities").select(
            "id,commodity_code,name,category,scientific_name,default_unit"
        ).eq("is_active", True).order("name").execute()
        return {"ok": True, "data": rows.data or []}
    except Exception as exc:
        raise HTTPException(502, "Could not load commodity registry") from exc


class MarketPriceObservation(BaseModel):
    commodity_id: str
    source_id: str
    geography_country: str = Field(default="Nigeria", min_length=2, max_length=80)
    geography_state: Optional[str] = Field(default=None, max_length=80)
    geography_lga: Optional[str] = Field(default=None, max_length=100)
    market_name: Optional[str] = Field(default=None, max_length=160)
    market_type: Literal["farm_gate", "wholesale", "retail", "export", "import", "exchange", "other"]
    observed_on: date
    price: float = Field(ge=0, le=1_000_000_000_000)
    currency: str = Field(min_length=3, max_length=3)
    unit: str = Field(min_length=1, max_length=40)
    quality_grade: Optional[str] = Field(default=None, max_length=80)
    collection_method: Literal["official_publication", "market_survey", "exchange_feed", "partner_feed", "manual_verified", "other"]
    sample_size: Optional[int] = Field(default=None, ge=0)
    confidence_level: Optional[float] = Field(default=None, ge=0, le=100)
    notes: Optional[str] = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def validate_currency(self):
        if not self.currency.isalpha():
            raise ValueError("currency must contain three letters")
        return self


class MarketPriceImport(BaseModel):
    observations: List[MarketPriceObservation] = Field(min_length=1, max_length=500)


def require_ingestion_key(provided: Optional[str]):
    expected = os.environ.get("ECONOMICSID_INGESTION_KEY", "")
    if not expected or not provided or not secrets.compare_digest(provided, expected):
        raise HTTPException(403, "EconomicsID ingestion is not authorised")


def require_economic_reviewer(user_id: str):
    allowed = {
        value.strip() for value in os.environ.get("ECONOMICSID_REVIEWER_USER_IDS", "").split(",")
        if value.strip()
    }
    if not allowed or user_id not in allowed:
        raise HTTPException(403, "EconomicsID reviewer permission is not configured for this account")


@router.post("/admin/market-prices/import")
async def import_market_prices(
    req: MarketPriceImport,
    x_economicsid_ingestion_key: Optional[str] = Header(None),
):
    require_ingestion_key(x_economicsid_ingestion_key)
    s = db()
    source_ids = list({item.source_id for item in req.observations})
    commodity_ids = list({item.commodity_id for item in req.observations})
    sources = s.table("economicsid_economic_sources").select("id").in_(
        "id", source_ids
    ).eq("verification_status", "verified").execute()
    commodities = s.table("economicsid_commodities").select("id").in_(
        "id", commodity_ids
    ).eq("is_active", True).execute()
    valid_sources = {row["id"] for row in (sources.data or [])}
    valid_commodities = {row["id"] for row in (commodities.data or [])}
    invalid = [
        {"index": i, "reason": "source_id is not a verified registered source"}
        for i, item in enumerate(req.observations) if item.source_id not in valid_sources
    ] + [
        {"index": i, "reason": "commodity_id is not an active registered commodity"}
        for i, item in enumerate(req.observations) if item.commodity_id not in valid_commodities
    ]
    if invalid:
        raise HTTPException(422, detail={"message": "Import contains unregistered references", "invalid_rows": invalid[:50]})
    rows = [{
        **item.model_dump(mode="json"),
        "verification_status": "pending",
        "verified_by": None,
        "verified_at": None,
    } for item in req.observations]
    try:
        inserted = s.table("economicsid_market_prices").insert(rows).execute()
        return {
            "ok": True, "received": len(rows), "inserted": len(inserted.data or []),
            "verification_status": "pending",
            "notice": "Imported observations are not visible to farmer market-price queries until a qualified reviewer verifies them.",
        }
    except Exception as exc:
        raise HTTPException(502, "Could not import market-price observations") from exc


@router.get("/review/market-prices")
async def review_queue(authorization: str = Header(None)):
    claims = current_user(authorization)
    require_economic_reviewer(claims["sub"])
    try:
        rows = db().table("economicsid_market_prices").select(
            "id,commodity_id,source_id,geography_country,geography_state,geography_lga,"
            "market_name,market_type,observed_on,price,currency,unit,collection_method,"
            "sample_size,confidence_level,notes,verification_status,created_at"
        ).eq("verification_status", "pending").order("created_at").limit(200).execute()
        return {"ok": True, "data": rows.data or []}
    except Exception as exc:
        raise HTTPException(502, "Could not load market-price review queue") from exc


@router.post("/review/market-prices/{observation_id}/verify")
async def verify_market_price(observation_id: str, authorization: str = Header(None)):
    claims = current_user(authorization)
    require_economic_reviewer(claims["sub"])
    s = db()
    try:
        before = s.table("economicsid_market_prices").select("*").eq(
            "id", observation_id
        ).limit(1).execute()
        if not before.data:
            raise HTTPException(404, "Market-price observation not found")
        record = before.data[0]
        if record["verification_status"] != "pending":
            raise HTTPException(409, "Only pending observations can be verified")
        updated = s.table("economicsid_market_prices").update({
            "verification_status": "verified",
            "verified_by": claims["sub"],
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }).eq("id", observation_id).eq("verification_status", "pending").execute()
        if not updated.data:
            raise HTTPException(409, "Observation was changed by another reviewer")
        s.table("economicsid_audit_log").insert({
            "actor_user_id": claims["sub"], "entity_type": "market_price",
            "entity_id": observation_id, "action": "verified",
            "before_state": {"verification_status": "pending"},
            "after_state": {"verification_status": "verified"},
            "reason": "Verified through EconomicsID reviewer workflow",
        }).execute()
        return {"ok": True, "data": updated.data[0], "audit_recorded": True}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, "Could not verify market-price observation") from exc



@router.get("/market-prices")
async def market_prices(
    commodity_id: str = Query(...),
    state: Optional[str] = None,
    lga: Optional[str] = None,
    currency: str = "NGN",
    authorization: str = Header(None),
):
    current_user(authorization)
    try:
        q = db().table("economicsid_market_prices").select(
            "id,commodity_id,source_id,geography_country,geography_state,geography_lga,"
            "market_name,observed_on,price,currency,unit,quality_grade,collection_method,"
            "verification_status,sample_size,confidence_level"
        ).eq("commodity_id", commodity_id).eq("verification_status", "verified").eq(
            "currency", currency.upper()
        ).order("observed_on", desc=True).limit(100)
        if state:
            q = q.eq("geography_state", state)
        if lga:
            q = q.eq("geography_lga", lga)
        rows = q.execute()
        return {"ok": True, "data": rows.data or [], "count": len(rows.data or []),
                "notice": "Only verified observations are returned. No observations means no defensible current price is available."}
    except Exception as exc:
        raise HTTPException(502, "Could not load verified market prices") from exc


@router.get("/market-prices/search")
async def search_market_prices(
    commodity_name: str = Query(..., min_length=2, max_length=120),
    state: Optional[str] = None,
    lga: Optional[str] = None,
    currency: str = "NGN",
    authorization: str = Header(None),
):
    current_user(authorization)
    try:
        s = db()
        commodity = s.table("economicsid_commodities").select("id,name,default_unit").ilike(
            "name", commodity_name.strip()
        ).eq("is_active", True).limit(1).execute()
        if not commodity.data:
            return {"ok": True, "data": [], "count": 0,
                    "notice": "Commodity is not yet registered. No price observation was inferred."}
        item = commodity.data[0]
        q = s.table("economicsid_market_prices").select(
            "id,commodity_id,source_id,geography_country,geography_state,geography_lga,"
            "market_name,market_type,observed_on,price,currency,unit,quality_grade,"
            "collection_method,verification_status,sample_size,confidence_level,notes"
        ).eq("commodity_id", item["id"]).eq("verification_status", "verified").eq(
            "currency", currency.upper()
        ).order("observed_on", desc=True).limit(100)
        if state:
            q = q.eq("geography_state", state)
        if lga:
            q = q.eq("geography_lga", lga)
        rows = q.execute()
        return {"ok": True, "commodity": item, "data": rows.data or [],
                "count": len(rows.data or []),
                "notice": "Only verified observations are returned. An empty result means no defensible verified price is available for this filter."}
    except Exception as exc:
        raise HTTPException(502, "Could not search verified market prices") from exc


@router.post("/analyse")
async def analyse_enterprise(req: EnterpriseAnalysis, authorization: str = Header(None)):
    claims = current_user(authorization)
    uid = claims["sub"]
    result = calculate(req)
    analysis_id = str(uuid.uuid4())
    s = db()
    if req.farm_plan_id:
        owned_plan = s.table("economicsid_farm_plans").select("id").eq(
            "id", req.farm_plan_id
        ).eq("user_id", uid).limit(1).execute()
        if not owned_plan.data:
            raise HTTPException(404, "Farm plan not found")
    run_row = {
        "id": analysis_id, "user_id": uid, "analysis_type": "enterprise_budget",
        "title": req.title, "input_data": req.model_dump(),
        "methodology_version": METHODOLOGY_VERSION, "model_name": "deterministic",
        "model_version": METHODOLOGY_VERSION, "currency": req.currency.upper(),
        "status": "completed", "uncertainty_notes": "User-entered assumptions; deterministic arithmetic; not a forecast.",
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        s.table("economicsid_analysis_runs").insert(run_row).execute()
        metrics = [
            ("revenue", "Expected revenue", result["expected_revenue"]),
            ("total_cost", "Total cost", result["total_cost"]),
            ("gross_margin", "Gross margin", result["gross_margin"]),
            ("net_profit", "Net profit", result["net_profit"]),
            ("roi_percent", "Return on investment", result["roi_percent"]),
            ("break_even_yield", "Break-even yield", result["break_even_yield"]),
            ("break_even_price", "Break-even price", result["break_even_price"]),
            ("npv", "Net present value", result["npv"]),
            ("irr_percent", "Internal rate of return", result["irr_percent"]),
        ]
        rows = [{
            "analysis_run_id": analysis_id, "metric_code": code, "metric_name": name,
            "numeric_value": value, "currency": req.currency.upper(),
            "unit": "%" if "percent" in code else req.yield_unit if code == "break_even_yield" else None,
            "calculation_method": METHODOLOGY_VERSION,
            "assumptions": result["assumptions"], "uncertainty": {"type": "input_sensitivity_not_estimated"},
            "source_ids": [],
        } for code, name, value in metrics if value is not None]
        if rows:
            s.table("economicsid_analysis_results").insert(rows).execute()
        return {"ok": True, "analysis_id": analysis_id, "methodology_version": METHODOLOGY_VERSION,
                "result": result}
    except Exception as exc:
        # Avoid returning database details or secrets to clients.
        raise HTTPException(502, "Analysis calculation succeeded but could not be saved") from exc


@router.post("/sensitivity")
async def sensitivity_analysis(req: EnterpriseAnalysis, authorization: str = Header(None)):
    current_user(authorization)
    base = calculate(req)
    scenarios = []
    for label, price_factor, yield_factor, cost_factor in [
        ("downside", 0.90, 0.90, 1.10),
        ("base", 1.00, 1.00, 1.00),
        ("upside", 1.10, 1.10, 0.95),
    ]:
        changed_costs = [
            item.model_copy(update={"unit_cost": item.unit_cost * cost_factor})
            for item in req.costs
        ]
        scenario = req.model_copy(update={
            "expected_price": req.expected_price * price_factor,
            "expected_yield": req.expected_yield * yield_factor,
            "costs": changed_costs,
            "fixed_costs": req.fixed_costs * cost_factor,
            "variable_cost_per_unit": req.variable_cost_per_unit * cost_factor,
            "annual_net_cashflows": None,
            "discount_rate": None,
        })
        out = calculate(scenario)
        scenarios.append({
            "scenario": label,
            "price_change_percent": round((price_factor - 1) * 100, 1),
            "yield_change_percent": round((yield_factor - 1) * 100, 1),
            "cost_change_percent": round((cost_factor - 1) * 100, 1),
            "revenue": out["expected_revenue"],
            "total_cost": out["total_cost"],
            "net_profit": out["net_profit"],
            "roi_percent": out["roi_percent"],
        })
    return {
        "ok": True,
        "methodology_version": METHODOLOGY_VERSION,
        "base_case": {"revenue": base["expected_revenue"], "total_cost": base["total_cost"],
                      "net_profit": base["net_profit"], "roi_percent": base["roi_percent"]},
        "scenarios": scenarios,
        "notice": "Illustrative deterministic shocks, not probabilistic forecasts. Replace scenario percentages with locally justified assumptions before investment decisions.",
    }


class InvestmentAnalysis(BaseModel):
    project_name: str = Field(min_length=1, max_length=160)
    sector: str = Field(min_length=1, max_length=80)
    currency: str = Field(default="NGN", min_length=3, max_length=3)
    projection_years: int = Field(default=5, ge=1, le=30)
    discount_rate: float = Field(ge=0, le=1)
    initial_capex: float = Field(gt=0, le=1_000_000_000_000_000)
    annual_net_cashflows: List[float] = Field(min_length=1, max_length=30)
    farm_plan_id: Optional[str] = None
    assumptions: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_investment(self):
        if len(self.annual_net_cashflows) != self.projection_years:
            raise ValueError("annual_net_cashflows length must equal projection_years")
        if len(self.currency) != 3 or not self.currency.isalpha():
            raise ValueError("currency must be a three-letter ISO-style code")
        return self


@router.post("/investment/analyse")
async def analyse_investment(req: InvestmentAnalysis, authorization: str = Header(None)):
    claims = current_user(authorization)
    s = db()
    if req.farm_plan_id:
        owned = s.table("economicsid_farm_plans").select("id").eq(
            "id", req.farm_plan_id
        ).eq("user_id", claims["sub"]).limit(1).execute()
        if not owned.data:
            raise HTTPException(404, "Farm plan not found")
    flows = [-req.initial_capex] + req.annual_net_cashflows
    npv_value = -req.initial_capex + npv(req.discount_rate, req.annual_net_cashflows)
    irr_value = irr_bisection(flows)
    cumulative = 0.0
    payback_years = None
    for year, flow in enumerate(req.annual_net_cashflows, start=1):
        prior = cumulative
        cumulative += flow
        if cumulative >= req.initial_capex:
            payback_years = (year - 1) + (
                (req.initial_capex - prior) / flow if flow > 0 else 0
            )
            break
    total_inflows = sum(req.annual_net_cashflows)
    roi = (total_inflows - req.initial_capex) / req.initial_capex * 100
    payload = {
        "user_id": claims["sub"], "farm_plan_id": req.farm_plan_id,
        "project_name": req.project_name, "sector": req.sector,
        "currency": req.currency.upper(), "projection_years": req.projection_years,
        "discount_rate": req.discount_rate, "initial_capex": req.initial_capex,
        "assumptions": req.assumptions, "cash_flows": req.annual_net_cashflows,
        "npv": round(npv_value, 2),
        "irr": round(irr_value, 6) if irr_value is not None else None,
        "payback_period_months": round(payback_years * 12, 2) if payback_years is not None else None,
        "roi_percent": round(roi, 2), "status": "draft",
    }
    try:
        saved = s.table("economicsid_investment_models").insert(payload).execute()
        return {
            "ok": True, "investment": saved.data[0] if saved.data else payload,
            "metrics": {
                "npv": round(npv_value, 2),
                "irr_percent": round(irr_value * 100, 2) if irr_value is not None else None,
                "payback_period_months": payload["payback_period_months"],
                "roi_percent": round(roi, 2),
                "cash_flows": req.annual_net_cashflows,
            },
            "notice": "IRR may have no unique solution for non-conventional cash flows. All projected cash flows are user-entered assumptions.",
        }
    except Exception as exc:
        raise HTTPException(502, "Could not save investment analysis") from exc


class RiskInput(BaseModel):
    risk_category: Literal["production", "price", "market_access", "climate", "financial", "operational", "policy", "logistics", "biosecurity", "other"]
    risk_name: str = Field(min_length=1, max_length=160)
    likelihood_score: int = Field(ge=1, le=5)
    impact_score: int = Field(ge=1, le=5)
    exposure_amount: Optional[float] = Field(default=None, ge=0)
    currency: str = Field(default="NGN", min_length=3, max_length=3)
    mitigation_plan: Optional[str] = Field(default=None, max_length=3000)
    farm_plan_id: Optional[str] = None
    analysis_run_id: Optional[str] = None
    evidence: dict = Field(default_factory=dict)


@router.post("/risks")
async def create_risk_assessment(req: RiskInput, authorization: str = Header(None)):
    claims = current_user(authorization)
    s = db()
    if req.farm_plan_id:
        owned = s.table("economicsid_farm_plans").select("id").eq(
            "id", req.farm_plan_id
        ).eq("user_id", claims["sub"]).limit(1).execute()
        if not owned.data:
            raise HTTPException(404, "Farm plan not found")
    if req.analysis_run_id:
        owned_run = s.table("economicsid_analysis_runs").select("id").eq(
            "id", req.analysis_run_id
        ).eq("user_id", claims["sub"]).limit(1).execute()
        if not owned_run.data:
            raise HTTPException(404, "Analysis not found")
    score = req.likelihood_score * req.impact_score
    severity = "low" if score <= 4 else "moderate" if score <= 9 else "high" if score <= 16 else "critical"
    payload = {
        "user_id": claims["sub"], "farm_plan_id": req.farm_plan_id,
        "analysis_run_id": req.analysis_run_id, "risk_category": req.risk_category,
        "risk_name": req.risk_name, "likelihood_score": req.likelihood_score,
        "impact_score": req.impact_score, "exposure_amount": req.exposure_amount,
        "currency": req.currency.upper(), "mitigation_plan": req.mitigation_plan,
        "evidence": {**req.evidence, "risk_score": score, "severity": severity,
                     "scoring_method": "likelihood_1_to_5_times_impact_1_to_5"},
    }
    try:
        saved = s.table("economicsid_risk_assessments").insert(payload).execute()
        return {"ok": True, "risk": saved.data[0] if saved.data else payload,
                "score": score, "severity": severity,
                "notice": "This is a structured qualitative risk score, not a statistically estimated probability."}
    except Exception as exc:
        raise HTTPException(502, "Could not save risk assessment") from exc


@router.get("/risks")
async def list_risk_assessments(authorization: str = Header(None)):
    claims = current_user(authorization)
    try:
        rows = db().table("economicsid_risk_assessments").select(
            "id,farm_plan_id,analysis_run_id,risk_category,risk_name,likelihood_score,"
            "impact_score,exposure_amount,currency,mitigation_plan,evidence,assessed_at"
        ).eq("user_id", claims["sub"]).order("assessed_at", desc=True).limit(100).execute()
        return {"ok": True, "data": rows.data or []}
    except Exception as exc:
        raise HTTPException(502, "Could not load risk assessments") from exc


@router.get("/analysis")
async def list_analysis_history(
    limit: int = Query(20, ge=1, le=100),
    authorization: str = Header(None),
):
    claims = current_user(authorization)
    try:
        rows = db().table("economicsid_analysis_runs").select(
            "id,farm_plan_id,analysis_type,title,currency,status,methodology_version,"
            "uncertainty_notes,created_at,completed_at"
        ).eq("user_id", claims["sub"]).order("created_at", desc=True).limit(limit).execute()
        return {"ok": True, "data": rows.data or []}
    except Exception as exc:
        raise HTTPException(502, "Could not load analysis history") from exc


@router.get("/analysis/{analysis_id}")
async def get_analysis_detail(analysis_id: str, authorization: str = Header(None)):
    claims = current_user(authorization)
    try:
        s = db()
        run = s.table("economicsid_analysis_runs").select(
            "id,farm_plan_id,analysis_type,title,input_data,methodology_version,currency,"
            "status,uncertainty_notes,created_at,completed_at"
        ).eq("id", analysis_id).eq("user_id", claims["sub"]).limit(1).execute()
        if not run.data:
            raise HTTPException(404, "Analysis not found")
        metrics = s.table("economicsid_analysis_results").select(
            "metric_code,metric_name,numeric_value,text_value,currency,unit,"
            "calculation_method,assumptions,uncertainty,source_ids"
        ).eq("analysis_run_id", analysis_id).execute()
        return {"ok": True, "analysis": run.data[0], "metrics": metrics.data or []}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, "Could not load analysis detail") from exc


class CostBenchmarkObservation(BaseModel):
    source_id: str
    cost_category: Literal[
        "land_preparation", "seed", "planting_material", "fertilizer", "soil_amendment",
        "crop_protection", "labour", "machinery", "irrigation", "energy", "feed",
        "veterinary", "fingerlings", "pond_management", "harvest", "processing",
        "storage", "transport", "packaging", "finance", "insurance", "land_rent", "other"
    ]
    item_name: str = Field(min_length=1, max_length=160)
    commodity_id: Optional[str] = None
    geography_country: str = Field(default="Nigeria", min_length=2, max_length=80)
    geography_state: Optional[str] = Field(default=None, max_length=80)
    geography_lga: Optional[str] = Field(default=None, max_length=100)
    observed_on: date
    amount: float = Field(ge=0, le=1_000_000_000_000)
    currency: str = Field(min_length=3, max_length=3)
    unit: str = Field(min_length=1, max_length=40)
    production_scale: Optional[str] = Field(default=None, max_length=80)
    production_system: Optional[str] = Field(default=None, max_length=100)
    assumptions: dict = Field(default_factory=dict)
    notes: Optional[str] = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def validate_currency(self):
        if not self.currency.isalpha():
            raise ValueError("currency must contain three letters")
        return self


class CostBenchmarkImport(BaseModel):
    observations: List[CostBenchmarkObservation] = Field(min_length=1, max_length=500)


@router.post("/admin/cost-benchmarks/import")
async def import_cost_benchmarks(
    req: CostBenchmarkImport,
    x_economicsid_ingestion_key: Optional[str] = Header(None),
):
    require_ingestion_key(x_economicsid_ingestion_key)
    s = db()
    source_ids = list({item.source_id for item in req.observations})
    sources = s.table("economicsid_economic_sources").select("id").in_(
        "id", source_ids
    ).eq("verification_status", "verified").execute()
    valid_sources = {row["id"] for row in (sources.data or [])}
    commodity_ids = list({item.commodity_id for item in req.observations if item.commodity_id})
    valid_commodities = set()
    if commodity_ids:
        commodities = s.table("economicsid_commodities").select("id").in_(
            "id", commodity_ids
        ).eq("is_active", True).execute()
        valid_commodities = {row["id"] for row in (commodities.data or [])}
    invalid = []
    for i, item in enumerate(req.observations):
        if item.source_id not in valid_sources:
            invalid.append({"index": i, "reason": "source_id is not a verified registered source"})
        if item.commodity_id and item.commodity_id not in valid_commodities:
            invalid.append({"index": i, "reason": "commodity_id is not an active registered commodity"})
    if invalid:
        raise HTTPException(422, detail={"message": "Import contains unregistered references", "invalid_rows": invalid[:50]})
    rows = [{
        **item.model_dump(mode="json"),
        "verification_status": "pending",
        "verified_by": None,
        "verified_at": None,
    } for item in req.observations]
    try:
        inserted = s.table("economicsid_cost_benchmarks").insert(rows).execute()
        return {
            "ok": True, "received": len(rows), "inserted": len(inserted.data or []),
            "verification_status": "pending",
            "notice": "Cost benchmarks remain excluded from farmer-facing reads until qualified reviewer approval.",
        }
    except Exception as exc:
        raise HTTPException(502, "Could not import cost benchmark observations") from exc


@router.get("/review/cost-benchmarks")
async def cost_benchmark_review_queue(authorization: str = Header(None)):
    claims = current_user(authorization)
    require_economic_reviewer(claims["sub"])
    try:
        rows = db().table("economicsid_cost_benchmarks").select(
            "id,source_id,cost_category,item_name,commodity_id,geography_country,"
            "geography_state,geography_lga,observed_on,amount,currency,unit,"
            "production_scale,production_system,assumptions,notes,verification_status,created_at"
        ).eq("verification_status", "pending").order("created_at").limit(200).execute()
        return {"ok": True, "data": rows.data or []}
    except Exception as exc:
        raise HTTPException(502, "Could not load cost benchmark review queue") from exc


@router.post("/review/cost-benchmarks/{benchmark_id}/verify")
async def verify_cost_benchmark(benchmark_id: str, authorization: str = Header(None)):
    claims = current_user(authorization)
    require_economic_reviewer(claims["sub"])
    s = db()
    try:
        before = s.table("economicsid_cost_benchmarks").select("*").eq(
            "id", benchmark_id
        ).limit(1).execute()
        if not before.data:
            raise HTTPException(404, "Cost benchmark not found")
        if before.data[0]["verification_status"] != "pending":
            raise HTTPException(409, "Only pending cost benchmarks can be verified")
        updated = s.table("economicsid_cost_benchmarks").update({
            "verification_status": "verified",
            "verified_by": claims["sub"],
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }).eq("id", benchmark_id).eq("verification_status", "pending").execute()
        if not updated.data:
            raise HTTPException(409, "Benchmark was changed by another reviewer")
        s.table("economicsid_audit_log").insert({
            "actor_user_id": claims["sub"], "entity_type": "cost_benchmark",
            "entity_id": benchmark_id, "action": "verified",
            "before_state": {"verification_status": "pending"},
            "after_state": {"verification_status": "verified"},
            "reason": "Verified through EconomicsID reviewer workflow",
        }).execute()
        return {"ok": True, "data": updated.data[0], "audit_recorded": True}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, "Could not verify cost benchmark") from exc



@router.get("/cost-benchmarks")
async def list_cost_benchmarks(
    commodity_id: Optional[str] = None,
    state: Optional[str] = None,
    lga: Optional[str] = None,
    currency: str = "NGN",
    authorization: str = Header(None),
):
    current_user(authorization)
    try:
        q = db().table("economicsid_cost_benchmarks").select(
            "id,source_id,cost_category,item_name,commodity_id,geography_country,"
            "geography_state,geography_lga,observed_on,amount,currency,unit,"
            "production_scale,production_system,verification_status,assumptions,notes"
        ).eq("verification_status", "verified").eq("currency", currency.upper()).order(
            "observed_on", desc=True
        ).limit(100)
        if commodity_id:
            q = q.eq("commodity_id", commodity_id)
        if state:
            q = q.eq("geography_state", state)
        if lga:
            q = q.eq("geography_lga", lga)
        rows = q.execute()
        return {"ok": True, "data": rows.data or [], "count": len(rows.data or []),
                "notice": "Only independently verified cost benchmarks are returned."}
    except Exception as exc:
        raise HTTPException(502, "Could not load verified cost benchmarks") from exc


@router.get("/sources")
async def list_economic_sources(authorization: str = Header(None)):
    current_user(authorization)
    try:
        rows = db().table("economicsid_economic_sources").select(
            "id,source_name,publisher,source_type,source_url,doi,publication_title,"
            "authors,publication_year,access_type,geography_scope,methodology,limitations,"
            "verification_status,verified_at,evidence_notes"
        ).eq("verification_status", "verified").order("source_name").limit(200).execute()
        return {"ok": True, "data": rows.data or []}
    except Exception as exc:
        raise HTTPException(502, "Could not load verified economic sources") from exc


@router.get("/policies")
async def list_economic_policies(
    country: str = "Nigeria",
    authorization: str = Header(None),
):
    current_user(authorization)
    try:
        rows = db().table("economicsid_policy_records").select(
            "id,source_id,policy_name,policy_type,issuing_authority,jurisdiction,"
            "effective_from,effective_to,summary,eligibility_rules,economic_impact_evidence,"
            "verification_status,verified_at"
        ).eq("verification_status", "verified").order("effective_from", desc=True).limit(100).execute()
        data = [row for row in (rows.data or []) if
                not row.get("jurisdiction") or row["jurisdiction"].get("country") in (None, country)]
        return {"ok": True, "data": data}
    except Exception as exc:
        raise HTTPException(502, "Could not load verified agricultural policies") from exc


@router.get("/value-chain/{commodity_id}")
async def get_value_chain(commodity_id: str, authorization: str = Header(None)):
    current_user(authorization)
    try:
        rows = db().table("economicsid_value_chain_nodes").select(
            "id,commodity_id,stage_code,stage_name,geography,typical_costs,"
            "value_addition,constraints,source_ids,verification_status"
        ).eq("commodity_id", commodity_id).eq("verification_status", "verified").order(
            "stage_code"
        ).execute()
        return {"ok": True, "data": rows.data or [],
                "notice": "Unverified value-chain records are intentionally excluded."}
    except Exception as exc:
        raise HTTPException(502, "Could not load verified value-chain data") from exc


class PlanCreate(BaseModel):
    plan_name: str = Field(min_length=1, max_length=160)
    enterprise_type: str = Field(min_length=1, max_length=80)
    commodity_id: Optional[str] = None
    country: str = Field(default="Nigeria", min_length=2, max_length=80)
    state: Optional[str] = None
    lga: Optional[str] = None
    community: Optional[str] = None
    area_value: Optional[float] = Field(default=None, gt=0)
    area_unit: Optional[str] = None
    production_cycle: Optional[str] = None
    currency: str = Field(default="NGN", min_length=3, max_length=3)
    assumptions: dict = Field(default_factory=dict)


@router.post("/plans")
async def create_plan(req: PlanCreate, authorization: str = Header(None)):
    claims = current_user(authorization)
    payload = req.model_dump()
    payload["user_id"] = claims["sub"]
    payload["currency"] = req.currency.upper()
    try:
        row = db().table("economicsid_farm_plans").insert(payload).execute()
        if not row.data:
            raise RuntimeError("Insert returned no row")
        return {"ok": True, "plan": row.data[0]}
    except Exception as exc:
        raise HTTPException(502, "Could not save farm enterprise plan") from exc


@router.get("/plans")
async def get_plans(authorization: str = Header(None)):
    claims = current_user(authorization)
    try:
        rows = db().table("economicsid_farm_plans").select(
            "id,plan_name,enterprise_type,country,state,lga,community,area_value,area_unit,"
            "production_cycle,currency,status,created_at"
        ).eq("user_id", claims["sub"]).order("created_at", desc=True).limit(100).execute()
        return {"ok": True, "data": rows.data or []}
    except Exception as exc:
        raise HTTPException(502, "Could not load farm enterprise plans") from exc
