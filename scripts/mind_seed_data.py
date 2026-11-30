#!/usr/bin/env python3
# This project was developed with assistance from AI tools.
"""Part 2 of 2: Seed all project data into MIND for the loan origination project.

Reads folder IDs from scripts/mind_folder_ids.json (created by Part 1), then
seeds 33 entries across 6 categories:

  Borrower Profiles      10  (mind_crm)
  Application Summaries  10  (mind_remember)
  Underwriting Decisions  4  (mind_remember)
  LO Pipeline Notes       3  (mind_remember)
  Compliance Precedents   5  (mind_remember)
  CEO Portfolio Analysis  1  (mind_remember)

Run from the packages/api directory (where the venv lives):
    uv run python ../../scripts/mind_seed_data.py

Optional flags:
    --dry-run      Show what would be seeded without calling MIND
    --debug        Print raw tool schemas and responses
    --section X    Seed only one section: borrowers|applications|decisions|
                   lo_notes|compliance|ceo
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
FOLDER_IDS_PATH = ROOT / "scripts" / "mind_folder_ids.json"


# ---------------------------------------------------------------------------
# .env loader
# ---------------------------------------------------------------------------

def _load_env() -> dict[str, str]:
    env_file = ROOT / ".env"
    if not env_file.exists():
        raise FileNotFoundError(f".env not found at {env_file}")
    env: dict[str, str] = {}
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        env[key.strip()] = val.strip().strip('"').strip("'")
    return env


# ---------------------------------------------------------------------------
# Response helpers
# ---------------------------------------------------------------------------

def _parse_response(raw) -> dict:
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"raw": raw}
    if isinstance(raw, list) and raw:
        item = raw[0]
        if isinstance(item, dict):
            text = item.get("text") or str(item)
        else:
            text = getattr(item, "text", None) or str(item)
        try:
            return json.loads(text)
        except (json.JSONDecodeError, TypeError):
            return {"raw": text}
    if isinstance(raw, dict):
        return raw
    return {"raw": str(raw)}


def _extract_id(data: dict) -> str | None:
    for path in [["folder", "id"], ["id"], ["contact_id"], ["memory_id"], ["document", "id"], ["data", "id"], ["result", "id"]]:
        node = data
        for key in path:
            if isinstance(node, dict):
                node = node.get(key)
            else:
                node = None
                break
        if node and isinstance(node, str):
            return node
    return None


# ---------------------------------------------------------------------------
# Seed data -- plain dicts derived from fixtures.py (no enum imports needed)
# ---------------------------------------------------------------------------

BORROWER_PROFILES = [
    {
        "name": "Sarah Mitchell",
        "email": "sarah.mitchell@example.com",
        "notes": (
            "Primary borrower. Employer: TechCorp Inc. Annual income: $102,000. "
            "Credit score: 742. Total assets: $95,000. Monthly debts: $2,400. "
            "DTI: 28.2%. 3 active applications (Conventional 30, Conventional 15, CTC). "
            "Co-borrower Jennifer Mitchell on the Elm Street app."
        ),
    },
    {
        "name": "Jennifer Mitchell",
        "email": "jennifer.mitchell@example.com",
        "notes": (
            "Co-borrower (spouse of Sarah Mitchell). Credit score: 735. "
            "Outstanding debt: $38,500. No derogatory marks. "
            "Co-applicant on Sarah's Elm Street Conventional 30 application."
        ),
    },
    {
        "name": "Emily Rodriguez",
        "email": "emily.rodriguez@example.com",
        "notes": (
            "Borrower. Employer: Riverside Healthcare. Annual income: $74,400. "
            "Credit score: 688. Total assets: $42,000. Monthly debts: $1,800. "
            "DTI: 29.0%. FHA application for 5678 Oak Ave Aurora CO. "
            "Bank statement flagged: wrong account period, missing pages. "
            "Also listed as co-borrower on Michael Johnson's Jumbo application."
        ),
    },
    {
        "name": "Michael Johnson",
        "email": "michael.johnson@example.com",
        "notes": (
            "High-value borrower. Employer: Johnson & Partners LLP. Annual income: $216,000. "
            "Credit score: 780. Total assets: $450,000. Monthly debts: $5,400. "
            "DTI: 30.0%. Jumbo $650K on 3456 Cedar Blvd Cherry Hills Village CO. "
            "Status: Conditional Approval. Rate locked at 6.875% (expires ~35 days). "
            "Condition outstanding: final title insurance commitment."
        ),
    },
    {
        "name": "Robert Kim",
        "email": "robert.kim@example.com",
        "notes": (
            "HIGH RISK borrower. Employer: Mountain View Engineering. Annual income: $62,400. "
            "Credit score: 520. Total assets: $18,000. Monthly debts: $3,200. "
            "DTI: 61.5% -- well above 43% threshold. 9 outstanding accounts, 4 derogatory marks. "
            "Conventional 30 $475K on 2345 Birch Court Boulder CO. "
            "Status: Underwriting. Open conditions: employment verification, recent bank statements."
        ),
    },
    {
        "name": "Lisa Washington",
        "email": "lisa.washington@example.com",
        "notes": (
            "Borrower. Employer: US Department of Veterans Affairs. Annual income: $117,600. "
            "Credit score: 710. Total assets: $120,000. Monthly debts: $2,900. DTI: 29.6%. "
            "VA loan $380K on 6789 Maple Drive Fort Collins CO. "
            "Status: Underwriting. Open conditions: Certificate of Eligibility, VA appraisal. "
            "W2 flagged low resolution -- EIN missing. Assigned to James Torres."
        ),
    },
    {
        "name": "Thomas Nguyen",
        "email": "thomas.nguyen@example.com",
        "notes": (
            "Borrower. Employer: Centennial Software. Annual income: $126,000. "
            "Credit score: 780 (bureau: 725). Total assets: $160,000. "
            "Monthly debts: $3,150. DTI: 30.0%. Conventional 30 $350K on "
            "7890 Spruce Way Centennial CO. Status: Conditional Approval. "
            "Rate locked at 7.125%. 18 years credit history, no derogatory marks."
        ),
    },
    {
        "name": "Amanda Foster",
        "email": "amanda.foster@example.com",
        "notes": (
            "Borrower. Employer: Foster Design Studio. Annual income: $110,400. "
            "Credit score: 735. Total assets: $78,000. Monthly debts: $2,100. DTI: 22.8%. "
            "ARM $360K on 2100 Cherry Creek Drive Denver CO. Status: Application. "
            "Tax return flagged: unsigned document. Assigned to Marcus Williams."
        ),
    },
    {
        "name": "Daniel Ramirez",
        "email": "daniel.ramirez@example.com",
        "notes": (
            "Borrower. Employer: Greeley Farm Supply Co. Annual income: $85,200. "
            "Credit score: 695 (bureau: 612). Total assets: $35,000. "
            "Monthly debts: $1,950. DTI: 27.5%. USDA $265K on "
            "4520 Prairie View Road Greeley CO. Status: Underwriting. "
            "Tax return pending review (blurry scan). "
            "USDA conditions: property eligibility, 115% AMI income limit."
        ),
    },
    {
        "name": "Patricia Chang",
        "email": "patricia.chang@example.com",
        "notes": (
            "Borrower. Credit score: 648. Outstanding debt: $78,200. "
            "2 derogatory marks. 6 years credit history. "
            "No active application in current pipeline -- historical loan data only."
        ),
    },
]

APPLICATION_SUMMARIES = [
    {
        "title": "App: Sarah Mitchell -- Conventional 30 -- 1234 Elm St Denver",
        "content": (
            "Borrower: Sarah Mitchell (co-borrower Jennifer Mitchell). "
            "Loan type: Conventional 30-year. Amount: $320,000. "
            "Property: 1234 Elm Street, Denver, CO 80203. Value: $400,000. LTV: 80%. "
            "Stage: Application. DTI: 28.2%. Credit: 742. Income: $8,500/mo. "
            "Assigned LO: James Torres. Created 14 days ago. "
            "Documents: W2 accepted, pay stub accepted, bank statement flagged (outdated), "
            "driver license accepted. Action needed: borrower must resubmit current bank statement."
        ),
    },
    {
        "title": "App: Emily Rodriguez -- FHA -- 5678 Oak Ave Aurora",
        "content": (
            "Borrower: Emily Rodriguez. Loan type: FHA. Amount: $245,000. "
            "Property: 5678 Oak Avenue, Aurora, CO 80012. Value: $275,000. LTV: 89.1%. "
            "Stage: Application. DTI: 29.0%. Credit: 688. Income: $6,200/mo. "
            "Assigned LO: Sarah Patel. Created 10 days ago. "
            "Documents: W2 uploaded, bank statement flagged (wrong account period + missing pages), "
            "driver license accepted. W2 confidence scores acceptable. "
            "Action needed: bank statement resubmission required."
        ),
    },
    {
        "title": "App: Sarah Mitchell -- Conventional 15 -- 910 Pine Lane Lakewood",
        "content": (
            "Borrower: Sarah Mitchell. Loan type: Conventional 15-year. Amount: $200,000. "
            "Property: 910 Pine Lane, Lakewood, CO 80226. Value: $260,000. LTV: 76.9%. "
            "Stage: Application. DTI: 28.2%. Credit: 742. Income: $8,500/mo. "
            "Assigned LO: Sarah Patel. Created 7 days ago. "
            "Documents: pay stub flagged (partially illegible -- gross pay unreadable). "
            "Action needed: pay stub resubmission. Sarah's second active application."
        ),
    },
    {
        "title": "App: Amanda Foster -- ARM -- 2100 Cherry Creek Dr Denver",
        "content": (
            "Borrower: Amanda Foster. Loan type: Adjustable Rate Mortgage (5/1 ARM). "
            "Amount: $360,000. Property: 2100 Cherry Creek Drive, Denver, CO 80209. "
            "Value: $420,000. LTV: 85.7%. Stage: Application. DTI: 22.8%. Credit: 735. "
            "Income: $9,200/mo. Assigned LO: Marcus Williams. Created 5 days ago. "
            "Documents: W2 uploaded, pay stub uploaded, tax return flagged (unsigned). "
            "Action needed: borrower must sign and resubmit tax return."
        ),
    },
    {
        "title": "App: Robert Kim -- Conventional 30 -- 2345 Birch Court Boulder",
        "content": (
            "Borrower: Robert Kim. Loan type: Conventional 30-year. Amount: $475,000. "
            "Property: 2345 Birch Court, Boulder, CO 80301. Value: $550,000. LTV: 86.4%. "
            "Stage: Underwriting. DTI: 61.5% (HIGH). Credit: 520 (BELOW THRESHOLD). "
            "Income: $5,200/mo. Assets: $18,000 (LOW). Assigned LO: Marcus Williams. "
            "Created 28 days ago. All documents accepted. "
            "RISK FLAGS: DTI far exceeds 43% guideline; credit score below 620 minimum; "
            "minimal reserves. Open conditions: employment verification, 2 months bank statements."
        ),
    },
    {
        "title": "App: Lisa Washington -- VA Loan -- 6789 Maple Drive Fort Collins",
        "content": (
            "Borrower: Lisa Washington. Loan type: VA. Amount: $380,000. "
            "Property: 6789 Maple Drive, Fort Collins, CO 80525. Value: $410,000. LTV: 92.7%. "
            "Stage: Underwriting. DTI: 29.6%. Credit: 710. Income: $9,800/mo. "
            "Assigned LO: James Torres. Created 21 days ago. "
            "Documents: W2 pending review (low resolution, EIN missing), pay stub accepted, "
            "bank statement accepted (USAA), driver license accepted. "
            "Open conditions: Certificate of Eligibility required; VA appraisal minimum. "
            "Cleared: no outstanding federal debts."
        ),
    },
    {
        "title": "App: Daniel Ramirez -- USDA -- 4520 Prairie View Rd Greeley",
        "content": (
            "Borrower: Daniel Ramirez. Loan type: USDA Rural. Amount: $265,000. "
            "Property: 4520 Prairie View Road, Greeley, CO 80634. Value: $280,000. LTV: 94.6%. "
            "Stage: Underwriting. DTI: 27.5%. Credit: 695. Income: $7,100/mo. "
            "Assigned LO: Sarah Patel. Created 18 days ago. "
            "Documents: W2 accepted, pay stub accepted, bank statement accepted, "
            "tax return pending (blurry scan), driver license accepted. "
            "Open conditions: USDA property eligibility; income must not exceed 115% AMI. "
            "Responded: AMI income limit documentation submitted."
        ),
    },
    {
        "title": "App: Michael Johnson -- Jumbo -- 3456 Cedar Blvd Cherry Hills",
        "content": (
            "Borrowers: Michael Johnson (primary), Emily Rodriguez (co-borrower). "
            "Loan type: Jumbo. Amount: $650,000. "
            "Property: 3456 Cedar Boulevard, Cherry Hills Village, CO 80113. "
            "Value: $820,000. LTV: 79.3%. Stage: Conditional Approval. "
            "DTI: 30.0%. Credit: 780. Income: $18,000/mo. Assets: $450,000. "
            "Assigned LO: Sarah Patel. Created 42 days ago. "
            "Rate locked at 6.875% (expires ~35 days). "
            "Decision: Conditional Approval -- strong financials; title/insurance conditions required. "
            "Open: final title insurance commitment (due in 12 days). "
            "Cleared: hazard insurance binder with mortgagee clause."
        ),
    },
    {
        "title": "App: Thomas Nguyen -- Conventional 30 -- 7890 Spruce Way Centennial",
        "content": (
            "Borrower: Thomas Nguyen. Loan type: Conventional 30-year. Amount: $350,000. "
            "Property: 7890 Spruce Way, Centennial, CO 80112. Value: $425,000. LTV: 82.4%. "
            "Stage: Conditional Approval. DTI: 30.0%. Credit: 725. Income: $10,500/mo. "
            "Assigned LO: Marcus Williams. Created 35 days ago. "
            "Rate locked at 7.125% (expires ~40 days). All documents accepted. "
            "Decision: Conditional Approval -- acceptable risk profile. "
            "Responded: updated pay stub within 30 days. "
            "Cleared: flood zone determination certificate."
        ),
    },
    {
        "title": "App: Sarah Mitchell -- Conventional 30 -- 4567 Aspen Ridge Highlands Ranch [CTC]",
        "content": (
            "Borrower: Sarah Mitchell. Loan type: Conventional 30-year. Amount: $425,000. "
            "Property: 4567 Aspen Ridge, Highlands Ranch, CO 80129. Value: $510,000. LTV: 83.3%. "
            "Stage: Clear to Close. DTI: 28.2%. Credit: 742. Income: $8,500/mo. "
            "Assigned LO: James Torres. Created 60 days ago. "
            "Rate locked at 6.750% (expires ~25 days) -- EXPIRING SOON. "
            "Decision: APPROVED -- all conditions cleared, meets all underwriting requirements. "
            "Documents: all accepted including property appraisal ($510,000, Good condition). "
            "Open: proof of homeowners insurance (pre-closing). "
            "Cleared: employment verification, title insurance, final loan disclosure. "
            "Sarah's most advanced application -- ready to close."
        ),
    },
]

UNDERWRITING_DECISIONS = [
    {
        "title": "Decision: Sarah Mitchell -- APPROVED -- Conventional 30 $425K Highlands Ranch",
        "content": (
            "Decision: APPROVED (Clear to Close). Date: approximately 2 days ago. "
            "Underwriter: Maria Chen. "
            "Borrower: Sarah Mitchell. Loan: Conventional 30-year, $425,000. "
            "Property: 4567 Aspen Ridge, Highlands Ranch, CO 80129. "
            "Rationale: All conditions cleared. Borrower meets all underwriting requirements. "
            "Key metrics: credit 742, DTI 28.2%, LTV 83.3%, income $8,500/mo, assets $95,000. "
            "Full document package accepted including property appraisal at $510,000. "
            "One open pre-closing item: homeowners insurance proof. "
            "Rate locked at 6.750%. Loan officer: James Torres."
        ),
    },
    {
        "title": "Decision: Michael Johnson -- CONDITIONAL APPROVAL -- Jumbo $650K Cherry Hills",
        "content": (
            "Decision: CONDITIONAL APPROVAL. Date: approximately 7 days ago. "
            "Underwriter: Maria Chen. "
            "Borrowers: Michael Johnson (primary), Emily Rodriguez (co-borrower). "
            "Loan: Jumbo, $650,000. Property: 3456 Cedar Blvd, Cherry Hills Village, CO 80113. "
            "Rationale: Strong financials and credit history. Conditions for title and insurance "
            "must be satisfied before closing. "
            "Key metrics: credit 780, DTI 30.0%, LTV 79.3%, income $18,000/mo, assets $450,000. "
            "Outstanding condition: final title insurance commitment (due in 12 days). "
            "Cleared: hazard insurance binder. Rate locked at 6.875%. LO: Sarah Patel."
        ),
    },
    {
        "title": "Decision: Thomas Nguyen -- CONDITIONAL APPROVAL -- Conventional 30 $350K Centennial",
        "content": (
            "Decision: CONDITIONAL APPROVAL. Date: approximately 5 days ago. "
            "Underwriter: Maria Chen. "
            "Borrower: Thomas Nguyen. Loan: Conventional 30-year, $350,000. "
            "Property: 7890 Spruce Way, Centennial, CO 80112. "
            "Rationale: Acceptable risk profile. Standard conditions apply. "
            "Key metrics: credit 725, DTI 30.0%, LTV 82.4%, income $10,500/mo, assets $160,000. "
            "Responded condition: updated pay stub within 30 days of closing. "
            "Cleared: flood zone determination. Rate locked at 7.125%. LO: Marcus Williams."
        ),
    },
    {
        "title": "Risk Assessment: Robert Kim -- HIGH RISK -- Conventional 30 $475K Boulder",
        "content": (
            "Status: In Underwriting (pending decision). Reviewed by: Maria Chen. "
            "Borrower: Robert Kim. Loan: Conventional 30-year, $475,000. "
            "Property: 2345 Birch Court, Boulder, CO 80301. "
            "RISK FLAGS: "
            "1. Credit score 520 -- below 620 minimum for all conventional programs. "
            "2. DTI 61.5% -- far exceeds the 43% program threshold. "
            "3. Total assets $18,000 -- insufficient reserves (less than 2 months PITIA). "
            "4. 9 outstanding accounts with 4 derogatory marks. "
            "5. Requested $475K on $62,400 annual income. "
            "Open conditions: employment verification; 2 months recent bank statements. "
            "Likely outcome: denial unless significant compensating factors emerge. "
            "LO: Marcus Williams. Created 28 days ago."
        ),
    },
]

LO_PIPELINE_NOTES = [
    {
        "title": "LO Pipeline: James Torres -- November 2026",
        "content": (
            "Loan Officer: James Torres. Active applications: 3. "
            "1. Sarah Mitchell -- Conventional 30 $320K -- Stage: Application "
            "   (bank statement resubmission needed). "
            "2. Lisa Washington -- VA $380K -- Stage: Underwriting "
            "   (COE required, W2 low-resolution). "
            "3. Sarah Mitchell -- Conventional 30 $425K -- Stage: Clear to Close "
            "   (rate lock expiring ~25 days; homeowners insurance pending). "
            "Pipeline value: $1,125,000. "
            "Notes: Sarah Mitchell appears on 2 of Torres's 3 apps. "
            "CTC app is the priority -- rate lock expiry creates urgency. "
            "Lisa Washington VA loan needs COE from borrower before decision."
        ),
    },
    {
        "title": "LO Pipeline: Sarah Patel -- November 2026",
        "content": (
            "Loan Officer: Sarah Patel. Active applications: 4. "
            "1. Emily Rodriguez -- FHA $245K -- Stage: Application "
            "   (bank statement resubmission needed; wrong account period). "
            "2. Sarah Mitchell -- Conventional 15 $200K -- Stage: Application "
            "   (pay stub partially illegible; resubmission needed). "
            "3. Daniel Ramirez -- USDA $265K -- Stage: Underwriting "
            "   (USDA property eligibility open; tax return blurry). "
            "4. Michael Johnson -- Jumbo $650K -- Stage: Conditional Approval "
            "   (title insurance commitment due in 12 days). "
            "Pipeline value: $1,360,000. "
            "Notes: 2 of 4 apps in Application stage need document action. "
            "Johnson Jumbo is highest value -- title commitment is the blocker."
        ),
    },
    {
        "title": "LO Pipeline: Marcus Williams -- November 2026",
        "content": (
            "Loan Officer: Marcus Williams. Active applications: 3. "
            "1. Amanda Foster -- ARM $360K -- Stage: Application "
            "   (tax return unsigned; resubmission needed). "
            "2. Robert Kim -- Conventional 30 $475K -- Stage: Underwriting "
            "   (HIGH RISK: DTI 61.5%, credit 520; likely denial). "
            "3. Thomas Nguyen -- Conventional 30 $350K -- Stage: Conditional Approval "
            "   (pay stub condition responded; closing near). "
            "Pipeline value: $1,185,000. "
            "Notes: Kim application is high-risk and in underwriting -- "
            "prepare borrower for probable denial conversation. "
            "Nguyen near closing; monitor rate lock (expires ~40 days)."
        ),
    },
]

COMPLIANCE_PRECEDENTS = [
    {
        "title": "Compliance: DTI Limits -- Conventional and FHA Programs",
        "content": (
            "Debt-to-Income (DTI) limits by program: "
            "Conventional (Fannie/Freddie): maximum 45% with strong compensating factors; "
            "43% is the standard threshold for most lenders. "
            "FHA: maximum 57% backend DTI with AUS approval; standard guideline is 43%. "
            "VA: no hard DTI cap; residual income is the primary measure. "
            "USDA: 41% backend DTI; exceptions up to 44% with strong compensating factors. "
            "Jumbo: lender-specific, typically 43% or lower. "
            "Note: a borrower with DTI over 43% (e.g., Robert Kim at 61.5%) faces denial "
            "on all conventional and FHA programs without exceptional compensating factors. "
            "Source: Fannie Mae SEL guidance, FHA handbook 4000.1, VA Lenders Handbook ch. 4."
        ),
    },
    {
        "title": "Compliance: VA Loan Eligibility -- Certificate of Eligibility",
        "content": (
            "VA loan requirements: Borrower must provide a Certificate of Eligibility (COE) "
            "confirming active duty, veteran, or surviving spouse status. "
            "COE can be obtained via VA eBenefits portal, lender submission to VA, or "
            "Form DD-214 for veterans. "
            "VA appraisal: property must meet VA Minimum Property Requirements (MPRs). "
            "An MPR-compliant appraisal is required before closing. "
            "No down payment required for full entitlement. No PMI; VA funding fee applies "
            "(can be financed into loan). "
            "Federal debt check: VA requires no outstanding federal delinquencies -- "
            "verify via CAIVRS. "
            "Residual income: minimum residual income by region and family size must be met. "
            "Source: VA Lenders Handbook (VA Pamphlet 26-7), chapters 4 and 11."
        ),
    },
    {
        "title": "Compliance: USDA Rural Development -- Eligibility Rules",
        "content": (
            "USDA Section 502 Guaranteed Loan eligibility rules: "
            "1. Property must be in a USDA-designated rural area -- verify at eligibility.sc.egov.usda.gov. "
            "2. Household income must not exceed 115% of area median income (AMI) for the county. "
            "   (For Greeley CO, Weld County AMI 2026 ~ $95,000; 115% threshold ~ $109,250.) "
            "3. Borrower must lack adequate housing (cannot own another adequate dwelling). "
            "4. No down payment required. Upfront guarantee fee 1% (can be financed) + "
            "   annual fee 0.35% of outstanding balance. "
            "5. DTI: 29% frontend / 41% backend guideline; exceptions with documentation. "
            "6. Minimum credit score varies by lender; USDA has no published minimum but "
            "   640 is the GUS automated threshold. "
            "Source: USDA HB-1-3555, 7 CFR Part 3555."
        ),
    },
    {
        "title": "Compliance: FHA Minimum Credit Score and MIP Requirements",
        "content": (
            "FHA minimum credit scores: "
            "620+ credit score: eligible for 3.5% minimum down payment. "
            "580-619: eligible for 3.5% down at lender discretion (many lenders require 620+). "
            "500-579: 10% minimum down payment required. "
            "Below 500: not eligible for FHA financing. "
            "Practical note: most lenders impose an overlay minimum of 620. "
            "A borrower at 598 (e.g., historical denial case) fails even FHA. "
            "Mortgage Insurance Premium (MIP): upfront 1.75% (financeable) + "
            "annual 0.55%-0.85% depending on LTV and term. "
            "MIP for life of loan if LTV > 90% at origination; "
            "cancellable at 11 years if LTV <= 90%. "
            "Source: FHA Handbook 4000.1, section II.A.4."
        ),
    },
    {
        "title": "Compliance: Jumbo Loan Requirements and Non-QM Thresholds",
        "content": (
            "Jumbo loans (above conforming limits): "
            "2026 conforming loan limit for single-family in Colorado: $806,500 "
            "(most counties; higher in high-cost areas). "
            "Any loan above the county conforming limit is a jumbo and not eligible for "
            "Fannie Mae / Freddie Mac purchase. "
            "Typical jumbo underwriting requirements: "
            "Credit score minimum: 700-720+ (lender-specific; 720+ for best pricing). "
            "LTV: typically 80% or less for best rates; some programs up to 90%. "
            "DTI: 43% or lower strongly preferred. "
            "Reserves: 12-24 months PITIA in liquid assets. "
            "Full income documentation required (self-employment: 2 years tax returns). "
            "Jumbo rates typically 0.25-0.75% above conforming. "
            "Example: Michael Johnson $650K Jumbo -- credit 780, DTI 30%, assets $450K "
            "-- strong candidate meeting all typical jumbo thresholds. "
            "Source: Lender product guidelines (not agency-mandated)."
        ),
    },
]

CEO_ANALYSES = [
    {
        "title": "CEO Portfolio Analysis -- November 2026",
        "content": (
            "PIPELINE OVERVIEW -- as of November 26, 2026. "
            "Active applications: 10 total across 4 stages. "
            "  Application stage: 4 (Sarah Mitchell x2, Emily Rodriguez, Amanda Foster) "
            "  Underwriting: 3 (Robert Kim HIGH RISK, Lisa Washington VA, Daniel Ramirez USDA) "
            "  Conditional Approval: 2 (Michael Johnson Jumbo, Thomas Nguyen Conv30) "
            "  Clear to Close: 1 (Sarah Mitchell Conv30 $425K -- rate lock expiring ~25 days) "
            ""
            "Active pipeline value: $3,270,000. "
            "Loan officers: 3 (James Torres 3 apps, Sarah Patel 4 apps, Marcus Williams 3 apps). "
            ""
            "RISK ALERTS: "
            "1. Robert Kim (Underwriting): DTI 61.5%, credit 520 -- likely denial. "
            "2. Sarah Mitchell CTC: rate lock expires in ~25 days -- closing urgency. "
            "3. Michael Johnson Jumbo: title insurance condition due in 12 days. "
            ""
            "HISTORICAL PERFORMANCE: "
            "28 closed loans (16 approved, 12 denied). "
            "Overall pull-through rate: 57% (16/28). "
            "Top denial reasons: DTI > 43% (5 cases), credit score below minimum (4 cases), "
            "appraisal shortfall (3 cases). "
            "Denial spike in Dec 2025 / Jan 2026 (6 of 12 denials in that 2-month window). "
            ""
            "LOAN MIX (active): "
            "Conventional 30: 4, Conventional 15: 1, FHA: 1, VA: 1, USDA: 1, ARM: 1, Jumbo: 1. "
            ""
            "TEAM: Underwriter Maria Chen handling all active UW decisions. "
            "No HMDA demographic data visible at CEO level (segregated access)."
        ),
    },
]


# ---------------------------------------------------------------------------
# Seeder
# ---------------------------------------------------------------------------

class Seeder:
    def __init__(self, tools: list, folder_ids: dict[str, str], debug: bool = False):
        self.tools = tools
        self.folder_ids = folder_ids
        self.debug = debug
        self._remember_tool = next((t for t in tools if t.name == "mind_remember"), None)
        self._crm_tool = next((t for t in tools if t.name == "mind_crm"), None)
        self.ok = 0
        self.warn = 0
        self.err = 0

    def _get_folder_id(self, key: str) -> str | None:
        fid = self.folder_ids.get(key)
        if not fid or fid in ("unknown", "error"):
            return None
        return fid

    async def _call_remember(self, title: str, content: str, folder_key: str) -> None:
        if self._remember_tool is None:
            print("  SKIP: mind_remember tool not available")
            self.warn += 1
            return

        args: dict = {"action": "create", "title": title, "content": content}
        folder_id = self._get_folder_id(folder_key)
        if folder_id:
            args["folder_id"] = folder_id

        short_title = title[:60] + ("..." if len(title) > 60 else "")
        print(f"  remember: {short_title} ...", end=" ", flush=True)
        try:
            raw = await self._remember_tool.ainvoke(args)
            if self.debug:
                print(f"\n    [DEBUG] {str(raw)[:300]}")
            data = _parse_response(raw)
            rid = _extract_id(data)
            if rid:
                print(f"OK (id={rid})")
                self.ok += 1
            else:
                print(f"WARNING -- no ID: {str(data)[:100]}")
                self.warn += 1
        except Exception as exc:
            print(f"ERROR: {exc}")
            self.err += 1

    async def _call_crm(self, name: str, email: str, notes: str, folder_key: str) -> None:
        if self._crm_tool is None:
            print("  SKIP: mind_crm tool not available -- falling back to mind_remember")
            await self._call_remember(
                title=f"Borrower Profile: {name}",
                content=f"Email: {email}\n{notes}",
                folder_key=folder_key,
            )
            return

        args: dict = {
            "action": "create",
            "name": name,
            "email": email,
            "notes": notes,
        }
        folder_id = self._get_folder_id(folder_key)
        if folder_id:
            args["folder_id"] = folder_id

        print(f"  crm: {name} ...", end=" ", flush=True)
        try:
            raw = await self._crm_tool.ainvoke(args)
            if self.debug:
                print(f"\n    [DEBUG] {str(raw)[:300]}")
            data = _parse_response(raw)
            cid = _extract_id(data)
            if cid:
                print(f"OK (id={cid})")
                self.ok += 1
            else:
                # mind_crm may not return an ID; treat non-error response as success
                raw_str = str(data)[:100]
                if "error" in raw_str.lower():
                    print(f"WARNING -- {raw_str}")
                    self.warn += 1
                else:
                    print("OK")
                    self.ok += 1
        except Exception as exc:
            print(f"ERROR: {exc}")
            self.err += 1

    async def seed_borrowers(self) -> None:
        print(f"\n[1/6] Borrower Profiles ({len(BORROWER_PROFILES)} entries via mind_crm)\n")
        for bp in BORROWER_PROFILES:
            await self._call_crm(
                name=bp["name"],
                email=bp["email"],
                notes=bp["notes"],
                folder_key="borrower_profiles",
            )

    async def seed_applications(self) -> None:
        print(f"\n[2/6] Application Summaries ({len(APPLICATION_SUMMARIES)} entries via mind_remember)\n")
        for app in APPLICATION_SUMMARIES:
            await self._call_remember(
                title=app["title"],
                content=app["content"],
                folder_key="application_summaries",
            )

    async def seed_decisions(self) -> None:
        print(f"\n[3/6] Underwriting Decisions ({len(UNDERWRITING_DECISIONS)} entries via mind_remember)\n")
        for dec in UNDERWRITING_DECISIONS:
            await self._call_remember(
                title=dec["title"],
                content=dec["content"],
                folder_key="underwriting_decisions",
            )

    async def seed_lo_notes(self) -> None:
        print(f"\n[4/6] LO Pipeline Notes ({len(LO_PIPELINE_NOTES)} entries via mind_remember)\n")
        for note in LO_PIPELINE_NOTES:
            await self._call_remember(
                title=note["title"],
                content=note["content"],
                folder_key="lo_pipeline_notes",
            )

    async def seed_compliance(self) -> None:
        print(f"\n[5/6] Compliance Precedents ({len(COMPLIANCE_PRECEDENTS)} entries via mind_remember)\n")
        for prec in COMPLIANCE_PRECEDENTS:
            await self._call_remember(
                title=prec["title"],
                content=prec["content"],
                folder_key="compliance_precedents",
            )

    async def seed_ceo(self) -> None:
        print(f"\n[6/6] CEO Portfolio Analysis ({len(CEO_ANALYSES)} entries via mind_remember)\n")
        for analysis in CEO_ANALYSES:
            await self._call_remember(
                title=analysis["title"],
                content=analysis["content"],
                folder_key="ceo_analyses",
            )

    def summary(self) -> None:
        total = self.ok + self.warn + self.err
        print(f"\n{'='*55}")
        print(f"Seeding complete: {total} attempted")
        print(f"  OK       {self.ok}")
        print(f"  Warnings {self.warn}")
        print(f"  Errors   {self.err}")
        print(f"{'='*55}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

SECTIONS = {
    "borrowers":    "seed_borrowers",
    "applications": "seed_applications",
    "decisions":    "seed_decisions",
    "lo_notes":     "seed_lo_notes",
    "compliance":   "seed_compliance",
    "ceo":          "seed_ceo",
}


async def run(section: str | None, dry_run: bool, debug: bool) -> None:
    env = _load_env()
    api_key = env.get("MIND_API_KEY", "")
    mcp_url = env.get("MIND_MCP_URL", "https://m-i-n-d.ai/mcp")

    if not api_key or not api_key.startswith("mind_"):
        print("ERROR: MIND_API_KEY missing or invalid in .env")
        sys.exit(1)

    if not FOLDER_IDS_PATH.exists():
        if dry_run:
            folder_ids = {}
            print(f"NOTE: {FOLDER_IDS_PATH.name} not found -- folder IDs will show as missing in dry-run")
        else:
            print(f"ERROR: {FOLDER_IDS_PATH} not found.")
            print("Run Part 1 first: uv run python ../../scripts/mind_seed_folders.py")
            sys.exit(1)
    else:
        folder_ids = json.loads(FOLDER_IDS_PATH.read_text(encoding="utf-8"))
        print(f"Folder IDs loaded from {FOLDER_IDS_PATH}")
        for key, fid in folder_ids.items():
            status = "OK" if fid not in ("unknown", "error") else fid.upper()
            print(f"  {key:<25} {fid}  [{status}]")

    total_entries = (
        len(BORROWER_PROFILES)
        + len(APPLICATION_SUMMARIES)
        + len(UNDERWRITING_DECISIONS)
        + len(LO_PIPELINE_NOTES)
        + len(COMPLIANCE_PRECEDENTS)
        + len(CEO_ANALYSES)
    )

    if dry_run:
        print(f"\n[DRY RUN] Would seed {total_entries} entries:")
        print(f"  Borrower Profiles      {len(BORROWER_PROFILES):>3}  (mind_crm)")
        print(f"  Application Summaries  {len(APPLICATION_SUMMARIES):>3}  (mind_remember)")
        print(f"  Underwriting Decisions {len(UNDERWRITING_DECISIONS):>3}  (mind_remember)")
        print(f"  LO Pipeline Notes      {len(LO_PIPELINE_NOTES):>3}  (mind_remember)")
        print(f"  Compliance Precedents  {len(COMPLIANCE_PRECEDENTS):>3}  (mind_remember)")
        print(f"  CEO Portfolio Analysis {len(CEO_ANALYSES):>3}  (mind_remember)")
        return

    print(f"\nConnecting to MIND MCP at {mcp_url} ...")

    from langchain_mcp_adapters.client import MultiServerMCPClient

    client = MultiServerMCPClient(
        {
            "mind": {
                "transport": "streamable_http",
                "url": mcp_url,
                "headers": {"Authorization": f"Bearer {api_key}"},
            }
        }
    )

    tools = await client.get_tools()
    print(f"Connected: {len(tools)} tools available")

    if debug:
        remember_tool = next((t for t in tools if t.name == "mind_remember"), None)
        crm_tool = next((t for t in tools if t.name == "mind_crm"), None)
        for tool in [remember_tool, crm_tool]:
            if tool:
                schema = getattr(tool, "args_schema", None)
                if schema:
                    print(f"\n[DEBUG] {tool.name} schema:\n{schema.schema_json(indent=2)}\n")

    seeder = Seeder(tools, folder_ids, debug=debug)

    sections_to_run = list(SECTIONS.keys()) if section is None else [section]
    for s in sections_to_run:
        method = getattr(seeder, SECTIONS[s])
        await method()

    seeder.summary()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Show plan without calling MIND")
    parser.add_argument("--debug", action="store_true", help="Print raw schemas and responses")
    parser.add_argument(
        "--section",
        choices=list(SECTIONS.keys()),
        help="Seed only one section",
    )
    args = parser.parse_args()
    asyncio.run(run(section=args.section, dry_run=args.dry_run, debug=args.debug))


if __name__ == "__main__":
    main()
