from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

from data import BUDGET


@dataclass
class TeamResult:
    total_cost: float
    budget_left: float
    overall_score: int
    value_score: int
    ceiling_score: int
    risk_score: int
    verdict: str
    summary: str
    transfer_judge: str
    biggest_problem: str
    best_move: str
    style_tag: str
    share_text: str
    premium_report: List[str]
    alt_moves: List[str]
    chip_advice: str


VERDICTS = [
    (84, "Elite upside"),
    (76, "Strong but template"),
    (68, "Safe but boring"),
    (58, "Overpriced"),
    (48, "High risk, thin value"),
    (0, "Cooked"),
]


def _average(items: List[Dict[str, Any]], key: str) -> float:
    return sum(x[key] for x in items) / max(len(items), 1)


def _style_tag(avg_ownership: float, risk_score: int, ceiling_score: int) -> str:
    if avg_ownership > 30 and risk_score < 40:
        return "Template-core"
    if risk_score > 62 and ceiling_score > 70:
        return "Chaos upside"
    if ceiling_score < 60:
        return "Floor-chasing"
    if avg_ownership < 15:
        return "Contrarian"
    return "Balanced"


def _transfer_judge(planned_transfers: int, free_transfers: int, overall_score: int, budget_left: float) -> str:
    paid_hits = max(0, planned_transfers - free_transfers)
    if paid_hits <= 0:
        return "No hit. Fine to stay flexible."
    penalty = paid_hits * 10
    if overall_score >= 78:
        return f"Avoid the -{penalty}. Your current team is already solid."
    if budget_left < 2 and planned_transfers > free_transfers:
        return f"The -{penalty} is only justified if you are fixing budget traps."
    if overall_score < 60:
        return f"A -{penalty} can be justified, but only for clear upside."
    return f"This -{penalty} looks thin. Roll or downgrade one premium slot."


def _pick_biggest_problem(budget_left: float, value: float, risk: float, ceiling: float) -> str:
    if budget_left < 0:
        return "You are over budget. The team is invalid until you free cash."
    if value < 58:
        return "You are paying premium prices without enough efficient value picks."
    if ceiling < 60:
        return "The team has too much floor and not enough round-winning upside."
    if risk > 70:
        return "Your lineup is too fragile. One bad weekend and the round collapses."
    return "The team is close, but one slot is too expensive for its likely return."


def _best_move(budget_left: float, value: float, risk: float, ceiling: float) -> str:
    if budget_left < 0:
        return "Downgrade one premium name and rebalance your mid-tier."
    if value < 58:
        return "Turn one expensive comfort pick into two efficient scorers."
    if ceiling < 60:
        return "Add one volatility play instead of stacking only safe picks."
    if risk > 70:
        return "Stabilize one punt slot before chasing more upside."
    return "Hold the core and fine-tune only one weak slot."


def _premium_report(verdict: str, overall: int, value: int, ceiling: int, risk: int, budget_left: float, style_tag: str) -> List[str]:
    return [
        f"Verdict context: {verdict} because your projected blend leans {style_tag.lower()} with an overall score of {overall}/100.",
        f"Value efficiency sits at {value}/100. That means your spend is {'efficient' if value >= 70 else 'shaky' if value < 58 else 'acceptable'}, not dominant.",
        f"Ceiling comes in at {ceiling}/100 and risk at {risk}/100. This team is {'built to spike' if ceiling >= 75 else 'more about floor than upside' if ceiling < 60 else 'moderately live'}.",
        f"Budget left: {budget_left:.1f}m. {'You still have flexibility for a late pivot.' if budget_left >= 1.5 else 'You are tight on flexibility.' if budget_left >= 0 else 'You must cut spend before lock.'}",
    ]


def _alt_moves(budget_left: float, value: int, ceiling: int, risk: int) -> List[str]:
    moves = []
    if budget_left < 0:
        moves.append("Cut one premium constructor first. Constructors are the easiest place to unlock budget.")
    else:
        moves.append("Keep one expensive anchor, then redistribute into your weakest driver slot.")
    if value < 58:
        moves.append("Swap one comfort pick for a mid-price value driver with cleaner cost efficiency.")
    else:
        moves.append("Preserve value. Do not break your best price-to-upside slot for a sideways move.")
    if risk > 68:
        moves.append("Replace your most volatile budget punt with a steadier scorer before taking a hit.")
    elif ceiling < 60:
        moves.append("Add one upside slot. This build is too polite to win a high-variance round.")
    else:
        moves.append("Roll if you can. This team does not need surgery, only sharper timing.")
    return moves


def _chip_advice(overall: int, ceiling: int, risk: int, planned_transfers: int, free_transfers: int) -> str:
    paid_hits = max(0, planned_transfers - free_transfers)
    if ceiling >= 80 and risk <= 45:
        return "No chip needed. Save leverage for a weaker baseline week."
    if paid_hits >= 2 and overall < 65:
        return "Wildcard-style thinking makes more sense than stacking hits into a weak structure."
    if risk >= 70:
        return "Avoid all-in chip aggression. Stabilize first, then press later."
    return "Use chips only if late news breaks heavily in your favor. Otherwise keep optionality."


def evaluate_team(drivers: List[Dict[str, Any]], constructors: List[Dict[str, Any]], planned_transfers: int, free_transfers: int) -> TeamResult:
    all_items = drivers + constructors
    total_cost = sum(x["price"] for x in all_items)
    budget_left = BUDGET - total_cost

    avg_form = _average(all_items, "form")
    avg_ceiling = _average(all_items, "ceiling")
    avg_risk_raw = _average(all_items, "risk")
    avg_ownership = _average(all_items, "ownership")

    value_score = max(20, min(100, int((avg_form * 1.15) - (total_cost - 75) * 1.3)))
    ceiling_score = max(20, min(100, int(avg_ceiling)))
    risk_score = max(20, min(100, int(avg_risk_raw)))

    budget_penalty = 0 if budget_left >= 0 else min(25, int(abs(budget_left) * 10))
    hit_penalty = max(0, planned_transfers - free_transfers) * 4
    overall_score = max(1, min(100, int(value_score * 0.36 + ceiling_score * 0.36 + (100 - risk_score) * 0.28 - budget_penalty - hit_penalty)))

    verdict = next(label for threshold, label in VERDICTS if overall_score >= threshold)
    style_tag = _style_tag(avg_ownership, risk_score, ceiling_score)
    summary = f"{verdict}. {style_tag} profile with {budget_left:.1f}m left and an overall score of {overall_score}/100."
    transfer_judge = _transfer_judge(planned_transfers, free_transfers, overall_score, budget_left)
    biggest_problem = _pick_biggest_problem(budget_left, value_score, risk_score, ceiling_score)
    best_move = _best_move(budget_left, value_score, risk_score, ceiling_score)
    share_text = (
        f"My F1 Fantasy team got rated '{verdict}' with {overall_score}/100. "
        f"Style: {style_tag}. Transfer verdict: {transfer_judge}"
    )
    premium_report = _premium_report(verdict, overall_score, value_score, ceiling_score, risk_score, budget_left, style_tag)
    alt_moves = _alt_moves(budget_left, value_score, ceiling_score, risk_score)
    chip_advice = _chip_advice(overall_score, ceiling_score, risk_score, planned_transfers, free_transfers)

    return TeamResult(
        total_cost=round(total_cost, 1),
        budget_left=round(budget_left, 1),
        overall_score=overall_score,
        value_score=value_score,
        ceiling_score=ceiling_score,
        risk_score=risk_score,
        verdict=verdict,
        summary=summary,
        transfer_judge=transfer_judge,
        biggest_problem=biggest_problem,
        best_move=best_move,
        style_tag=style_tag,
        share_text=share_text,
        premium_report=premium_report,
        alt_moves=alt_moves,
        chip_advice=chip_advice,
    )
