"""
OpenMind Web Engines: PlainWeb (Flat Similarity) vs MarketWeb ("Invisible Hand").

Both engines share:
  - The exact same FixCard representation
  - The exact same hybrid lexical + character-bigram similarity function
  - The exact same minimum similarity gate (MIN_SIM)
  - The exact same empty starting state (0 cards at Round 1)

The ONLY difference in MarketWeb is the internal market mechanism:
  1. Outcome Pricing: cards earn credit on cross-repo pytest passes and lose credit on failures.
  2. Diversity Multiplier: cards proven across multiple distinct coding styles outrank narrow single-style templates.
  3. Bankruptcy / Auto-Pruning: cards whose credit drops to <= 0.0 after >= 2 losses are automatically pruned.
"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple


_TOKEN_RE = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]{1,}")
_STOPWORDS = {
    "def", "return", "self", "none", "true", "false", "import", "from", "class",
    "raise", "assert", "test", "pytest", "failed", "error", "line", "file", "in",
    "the", "and", "for", "not", "with", "str", "int", "float", "bool", "list", "dict",
    "any", "typing", "dataclass", "frozen", "init", "value", "key", "data", "out",
}


def _tokenize(text: str) -> Set[str]:
    raw = _TOKEN_RE.findall((text or "").lower())
    out: Set[str] = set()
    for tok in raw:
        parts = [p for p in tok.split("_") if len(p) >= 2 and p not in _STOPWORDS]
        out.update(parts)
        if tok not in _STOPWORDS and len(tok) >= 3:
            out.add(tok)
    return out


def _char_trigrams(text: str) -> Set[str]:
    cleaned = re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()
    if len(cleaned) < 3:
        return {cleaned} if cleaned else set()
    return {cleaned[i : i + 3] for i in range(len(cleaned) - 2)}


def compute_similarity(query_text: str, card_text: str) -> float:
    """Deterministic hybrid Jaccard similarity over identifier sub-tokens and char trigrams."""
    q_tok, c_tok = _tokenize(query_text), _tokenize(card_text)
    tok_sim = (len(q_tok & c_tok) / len(q_tok | c_tok)) if (q_tok and c_tok) else 0.0

    q_tri, c_tri = _char_trigrams(query_text), _char_trigrams(card_text)
    tri_sim = (len(q_tri & c_tri) / len(q_tri | c_tri)) if (q_tri and c_tri) else 0.0

    return 0.70 * tok_sim + 0.30 * tri_sim


@dataclass
class FixCard:
    cid: str
    author_id: str
    round_published: int
    origin_family: str          # diagnostic metadata only (NEVER used for retrieval or ranking!)
    origin_style: str           # coding style of origin repo ("functional", "oop_class", "typed_service")
    signature_text: str         # anonymized error + buggy code signature used for retrieval
    fixed_code: str             # verified working solution from origin repo
    buggy_code: str             # original buggy snippet for context
    # Market state (used ONLY by MarketWeb; ignored by PlainWeb)
    balance: float = 1.0
    wins: int = 0
    losses: int = 0
    cross_style_wins: int = 0
    proven_styles: Set[str] = field(default_factory=set)
    active: bool = True
    bankrupt_round: Optional[int] = None

    def __post_init__(self) -> None:
        if not self.proven_styles:
            self.proven_styles = {self.origin_style}

    def outcome_multiplier(self) -> float:
        # Neutral new card (0w, 0l) -> 0.55 + 0.70 * 0.5 = 0.90
        # 1 win -> 0.55 + 0.70 * (2/3) = 1.017
        # 3 wins -> 0.55 + 0.70 * (4/5) = 1.110
        # 1 loss -> 0.55 + 0.70 * (1/3) = 0.783
        # 2 losses -> 0.55 + 0.70 * (1/4) = 0.725 (and bankrupt if balance <= 0)
        rate = (self.wins + 1.0) / (self.wins + self.losses + 2.0)
        return 0.55 + 0.70 * rate

    def diversity_multiplier(self) -> float:
        # 1 style -> 1.0x, 2 styles -> 1.2x, 3 styles -> 1.4x
        return 1.0 + 0.20 * max(0, len(self.proven_styles) - 1)


def make_card_cid(signature_text: str, fixed_code: str, author_id: str, round_idx: int) -> str:
    h = hashlib.sha256(f"{author_id}:{round_idx}:{signature_text[:200]}:{fixed_code}".encode()).hexdigest()
    return f"fc_{h[:12]}"


class PlainWeb:
    """Flat shared FixCard library: pure similarity retrieval, no pricing, no pruning."""

    MIN_SIM = 0.14

    def __init__(self) -> None:
        self.cards: Dict[str, FixCard] = {}
        self.pending_cards: List[FixCard] = []

    def stage_publish(self, card: FixCard) -> None:
        self.pending_cards.append(card)

    def stage_outcome(self, cid: str, passed: bool, consumer_style: str, round_idx: int) -> None:
        # PlainWeb ignores reuse outcomes (passive library)
        pass

    def commit_round(self, round_idx: int) -> Dict[str, Any]:
        added = 0
        for c in self.pending_cards:
            if c.cid not in self.cards:
                self.cards[c.cid] = c
                added += 1
        self.pending_cards.clear()
        return {"added": added, "bankrupted": 0, "active_cards": len(self.cards)}

    def retrieve(self, query_text: str) -> Tuple[Optional[FixCard], float, float]:
        """Returns (best_card, raw_sim, rank_score)."""
        best: Optional[FixCard] = None
        best_sim = 0.0
        for card in self.cards.values():
            sim = compute_similarity(query_text, card.signature_text)
            if sim >= self.MIN_SIM and sim > best_sim:
                best = card
                best_sim = sim
        return best, best_sim, best_sim

    def stats(self) -> Dict[str, Any]:
        return {
            "total_published": len(self.cards),
            "active_cards": len(self.cards),
            "bankrupt_cards": 0,
        }


class MarketWeb:
    """
    Market-scored FixCard Web ("Invisible Hand"):
      - Outcome pricing: +1.0 credit on cross-repo pass (+0.5 cross-style bonus), -0.75 on fail
      - Diversity multiplier: rewards cards verified across distinct coding styles
      - Auto-pruning (bankruptcy): prunes cards with >= 2 losses and balance <= 0.0
    """

    MIN_SIM = 0.14

    def __init__(self) -> None:
        self.cards: Dict[str, FixCard] = {}
        self.pending_cards: List[FixCard] = []
        self.pending_outcomes: List[Tuple[str, bool, str, int]] = []
        self.transactions: List[Dict[str, Any]] = []

    def stage_publish(self, card: FixCard) -> None:
        self.pending_cards.append(card)

    def stage_outcome(self, cid: str, passed: bool, consumer_style: str, round_idx: int) -> None:
        self.pending_outcomes.append((cid, passed, consumer_style, round_idx))

    def commit_round(self, round_idx: int) -> Dict[str, Any]:
        # 1. Settle reuse outcomes from this round
        bankrupted = 0
        for cid, passed, consumer_style, r_idx in self.pending_outcomes:
            card = self.cards.get(cid)
            if card is None:
                continue
            if passed:
                card.wins += 1
                is_cross = consumer_style != card.origin_style
                delta = 1.5 if is_cross else 1.0
                card.balance += delta
                if is_cross:
                    card.cross_style_wins += 1
                card.proven_styles.add(consumer_style)
            else:
                card.losses += 1
                delta = -0.75
                card.balance += delta
                if card.active and card.losses >= 2 and card.balance <= 0.0:
                    card.active = False
                    card.bankrupt_round = r_idx
                    bankrupted += 1
            self.transactions.append({
                "round": r_idx,
                "cid": cid,
                "origin_family": card.origin_family,
                "origin_style": card.origin_style,
                "consumer_style": consumer_style,
                "passed": passed,
                "delta": delta,
                "balance_after": round(card.balance, 3),
                "active_after": card.active,
            })
        self.pending_outcomes.clear()

        # 2. Admit newly verified cards published this round
        added = 0
        for c in self.pending_cards:
            if c.cid not in self.cards:
                self.cards[c.cid] = c
                added += 1
        self.pending_cards.clear()

        active = sum(1 for c in self.cards.values() if c.active)
        return {"added": added, "bankrupted": bankrupted, "active_cards": active}

    def retrieve(self, query_text: str) -> Tuple[Optional[FixCard], float, float]:
        """Returns (best_card, raw_sim, market_rank_score)."""
        best: Optional[FixCard] = None
        best_sim = 0.0
        best_rank = 0.0
        for card in self.cards.values():
            if not card.active:
                continue
            sim = compute_similarity(query_text, card.signature_text)
            if sim < self.MIN_SIM:
                continue
            rank = sim * card.outcome_multiplier() * card.diversity_multiplier()
            if rank > best_rank:
                best = card
                best_sim = sim
                best_rank = rank
        return best, best_sim, best_rank

    def stats(self) -> Dict[str, Any]:
        active = [c for c in self.cards.values() if c.active]
        bankrupt = [c for c in self.cards.values() if not c.active]
        multi_style = [c for c in active if len(c.proven_styles) >= 2]
        top_cards = sorted(self.cards.values(), key=lambda c: c.balance, reverse=True)[:5]
        return {
            "total_published": len(self.cards),
            "active_cards": len(active),
            "bankrupt_cards": len(bankrupt),
            "multi_style_active_cards": len(multi_style),
            "total_transactions": len(self.transactions),
            "top_cards": [
                {
                    "cid": c.cid,
                    "family": c.origin_family,
                    "origin_style": c.origin_style,
                    "proven_styles": sorted(c.proven_styles),
                    "wins": c.wins,
                    "losses": c.losses,
                    "balance": round(c.balance, 2),
                    "active": c.active,
                }
                for c in top_cards
            ],
            "bankrupt_details": [
                {
                    "cid": c.cid,
                    "family": c.origin_family,
                    "origin_style": c.origin_style,
                    "wins": c.wins,
                    "losses": c.losses,
                    "balance": round(c.balance, 2),
                    "bankrupt_round": c.bankrupt_round,
                }
                for c in bankrupt
            ],
        }
