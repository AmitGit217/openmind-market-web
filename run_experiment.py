#!/usr/bin/env python3
"""
OpenMind Market Web — Unbiased 3-Team Local Benchmark Runner.

All 3 teams use 10 IDENTICAL local LLMs (same model, same size, same temperature,
same per-task seeds, strictly 1 LLM call per task, zero pre-seeded cards):
  1. solo       — 10 identical models working completely alone (control)
  2. plain_web  — 10 identical models sharing verified FixCards via flat similarity retrieval
  3. market_web — 10 identical models sharing verified FixCards via MarketWeb
                  (outcome credit pricing + cross-style diversity weighting + bankruptcy pruning)
"""

from __future__ import annotations

import argparse
import ast
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from llama_cpp import Llama

from fixtures import BenchTask, FAMILY_TICKETS, build_schedule
from market import FixCard, MarketWeb, PlainWeb, make_card_cid
from sandbox import extract_python_code, is_ast_valid, run_sandbox_pytest

SOLO_SYS = (
    "You are an expert Python engineer. Implement the fixed Python module cleanly so all tests pass. "
    "Output ONLY the complete Python code inside a single ```python ... ``` code block."
)

ADAPT_SYS = (
    "You are an expert Python engineer. You are given a peer FixCard from another repository "
    "(which may use a different coding style or may be unrelated). "
    "If the FixCard matches the issue, adapt its logic to the exact target interface and coding style. "
    "If it looks unrelated or wrong, ignore it and implement the fix directly from the issue spec. "
    "Output ONLY the complete Python code inside a single ```python ... ``` code block."
)

def extract_interface(src: str) -> str:
    tree = ast.parse(src)
    lines = src.splitlines()
    out: List[str] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            out.append(lines[node.lineno - 1].strip())
        elif isinstance(node, ast.ClassDef):
            if any("dataclass" in lines[d.lineno - 1] for d in node.decorator_list):
                out.append("@dataclass")
            out.append(lines[node.lineno - 1].strip())
            for sub in node.body:
                if isinstance(sub, ast.FunctionDef):
                    out.append("    " + lines[sub.lineno - 1].strip())
                elif isinstance(sub, ast.AnnAssign):
                    out.append("    " + lines[sub.lineno - 1].strip())
    return "\n".join(out)

def short_error_line(err_output: str) -> str:
    for line in err_output.splitlines():
        if line.startswith("E   ") or line.startswith("FAILED "):
            return line.strip()[:160]
    return err_output.strip().splitlines()[-1][:160] if err_output.strip() else "pytest failed"

def build_solo_prompt(task: BenchTask, err_output: str) -> str:
    iface = extract_interface(task.repo_files[task.target_file])
    ticket = FAMILY_TICKETS[task.family]
    err_line = short_error_line(err_output)
    return (
        f"Fix {task.target_file} (style: {task.style}).\n"
        f"Required interface:\n```python\n{iface}\n```\n"
        f"Issue: {ticket}\n"
        f"Observed failure: {err_line}\n"
        f"Return ONLY the complete corrected Python file for {task.target_file}."
    )

def build_adapt_prompt(task: BenchTask, err_output: str, card: FixCard) -> str:
    iface = extract_interface(task.repo_files[task.target_file])
    ticket = FAMILY_TICKETS[task.family]
    err_line = short_error_line(err_output)
    return (
        f"Fix {task.target_file} (style: {task.style}).\n"
        f"Required interface:\n```python\n{iface}\n```\n"
        f"Issue: {ticket}\n"
        f"Observed failure: {err_line}\n\n"
        f"Peer FixCard (origin style: {card.origin_style}):\n"
        f"```python\n{card.fixed_code.strip()}\n```\n\n"
        f"Adapt the peer fix if relevant (or ignore if unrelated) and return ONLY the complete corrected Python file for {task.target_file}."
    )

def make_query_signature(task: BenchTask, err_output: str) -> str:
    buggy = task.repo_files[task.target_file]
    ticket = FAMILY_TICKETS[task.family]
    err_line = short_error_line(err_output)
    return f"{ticket}\n{task.target_file}\n{err_line}\n{buggy}"

@dataclass
class TaskRecord:
    arm: str
    round_idx: int
    agent_idx: int
    agent_id: str
    task_id: str
    family: str
    style: str
    is_recurring: bool
    passed: bool
    used_card: bool
    card_cid: Optional[str]
    card_origin_family: Optional[str]
    card_origin_style: Optional[str]
    family_match: Optional[bool]
    cross_style_borrow: Optional[bool]
    raw_sim: float
    rank_score: float
    published_cid: Optional[str]
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    llm_s: float
    sandbox_s: float
    wall_s: float
    ast_valid: bool

def precompute_buggy_errors(schedule: List[List[BenchTask]]) -> Dict[str, str]:
    errors: Dict[str, str] = {}
    for rnd in schedule:
        for task in rnd:
            ok, out = run_sandbox_pytest(task, task.repo_files[task.target_file])
            if ok:
                raise RuntimeError(f"Sanity check failed: buggy task {task.task_id} passed pytest!")
            errors[task.task_id] = out
    return errors

def run_arm(
    arm: str,
    llm: Llama,
    schedule: List[List[BenchTask]],
    buggy_errors: Dict[str, str],
    out_dir: Path,
    max_tokens: int = 260,
    temperature: float = 0.35,
) -> Dict[str, Any]:
    out_path = out_dir / f"arm_{arm}.json"
    web: Any = None
    if arm == "plain_web":
        web = PlainWeb()
    elif arm == "market_web":
        web = MarketWeb()

    records: List[TaskRecord] = []
    round_summaries: List[Dict[str, Any]] = []
    t_arm0 = time.perf_counter()

    print(f"\n=== STARTING ARM: {arm} ({len(schedule)} rounds x {len(schedule[0])} agents) ===", flush=True)

    for r_idx, round_tasks in enumerate(schedule):
        round_num = r_idx + 1
        r_pass = 0
        r_borrows = 0
        r_borrow_pass = 0
        r_cross_borrows = 0
        r_cross_pass = 0

        for a_idx, task in enumerate(round_tasks):
            t0 = time.perf_counter()
            agent_id = f"{arm}-A{a_idx + 1:02d}"
            seed = 4200 + r_idx * 100 + a_idx
            err_out = buggy_errors[task.task_id]
            query_sig = make_query_signature(task, err_out)

            card: Optional[FixCard] = None
            raw_sim = 0.0
            rank_score = 0.0
            if web is not None:
                card, raw_sim, rank_score = web.retrieve(query_sig)

            if card is not None:
                sys_msg = ADAPT_SYS
                user_msg = build_adapt_prompt(task, err_out, card)
            else:
                sys_msg = SOLO_SYS
                user_msg = build_solo_prompt(task, err_out)

            t_llm0 = time.perf_counter()
            out = llm.create_chat_completion(
                messages=[
                    {"role": "system", "content": sys_msg},
                    {"role": "user", "content": user_msg},
                ],
                max_tokens=max_tokens,
                temperature=temperature,
                seed=seed,
            )
            llm_s = time.perf_counter() - t_llm0
            usage = out["usage"]
            p_tok = int(usage["prompt_tokens"])
            c_tok = int(usage["completion_tokens"])
            code = extract_python_code(out["choices"][0]["message"]["content"] or "")
            ast_ok = is_ast_valid(code)

            t_sb0 = time.perf_counter()
            passed, _ = run_sandbox_pytest(task, code)
            sb_s = time.perf_counter() - t_sb0

            fam_match: Optional[bool] = None
            cross_style: Optional[bool] = None
            if card is not None:
                r_borrows += 1
                fam_match = card.origin_family == task.family
                cross_style = card.origin_style != task.style
                if passed:
                    r_borrow_pass += 1
                if cross_style:
                    r_cross_borrows += 1
                    if passed:
                        r_cross_pass += 1
                web.stage_outcome(card.cid, passed, task.style, round_num)

            pub_cid: Optional[str] = None
            if passed:
                r_pass += 1
                if web is not None:
                    pub_cid = make_card_cid(query_sig, code, agent_id, round_num)
                    new_card = FixCard(
                        cid=pub_cid,
                        author_id=agent_id,
                        round_published=round_num,
                        origin_family=task.family,
                        origin_style=task.style,
                        signature_text=query_sig,
                        fixed_code=code,
                        buggy_code=task.repo_files[task.target_file],
                    )
                    web.stage_publish(new_card)

            records.append(TaskRecord(
                arm=arm,
                round_idx=round_num,
                agent_idx=a_idx,
                agent_id=agent_id,
                task_id=task.task_id,
                family=task.family,
                style=task.style,
                is_recurring=task.is_recurring,
                passed=passed,
                used_card=card is not None,
                card_cid=card.cid if card else None,
                card_origin_family=card.origin_family if card else None,
                card_origin_style=card.origin_style if card else None,
                family_match=fam_match,
                cross_style_borrow=cross_style,
                raw_sim=round(raw_sim, 4),
                rank_score=round(rank_score, 4),
                published_cid=pub_cid,
                prompt_tokens=p_tok,
                completion_tokens=c_tok,
                total_tokens=p_tok + c_tok,
                llm_s=round(llm_s, 3),
                sandbox_s=round(sb_s, 3),
                wall_s=round(time.perf_counter() - t0, 3),
                ast_valid=ast_ok,
            ))

        commit_info = web.commit_round(round_num) if web is not None else {"added": 0, "bankrupted": 0, "active_cards": 0}
        cum_pass = sum(1 for r in records if r.passed)
        elapsed = time.perf_counter() - t_arm0
        rs = {
            "round": round_num,
            "pass": r_pass,
            "total": len(round_tasks),
            "cum_pass": cum_pass,
            "cum_total": len(records),
            "cum_rate": round(100.0 * cum_pass / len(records), 2),
            "borrows": r_borrows,
            "borrow_pass": r_borrow_pass,
            "cross_style_borrows": r_cross_borrows,
            "cross_style_pass": r_cross_pass,
            **commit_info,
            "elapsed_s": round(elapsed, 1),
        }
        round_summaries.append(rs)
        print(
            f"[{arm:10s} | R{round_num:02d}/{len(schedule):02d}] "
            f"pass={r_pass:2d}/10 | cum={cum_pass:3d}/{len(records):3d} ({rs['cum_rate']:5.1f}%) | "
            f"borrows={r_borrows:2d} (ok={r_borrow_pass:2d}) | active={commit_info['active_cards']:3d} "
            f"bankrupt+={commit_info['bankrupted']} | elapsed={elapsed:5.0f}s",
            flush=True,
        )

        payload = {
            "meta": {
                "arm": arm,
                "completed_rounds": round_num,
                "total_rounds": len(schedule),
                "total_wall_s": round(elapsed, 2),
            },
            "web_stats": web.stats() if web is not None else {},
            "round_summaries": round_summaries,
            "records": [asdict(r) for r in records],
        }
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return payload

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-path", type=Path, required=True)
    ap.add_argument("--rounds", type=int, default=12)
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--out-dir", type=Path, default=Path("results"))
    ap.add_argument("--arms", type=str, default="solo,plain_web,market_web")
    args = ap.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    schedule = build_schedule(rounds=args.rounds, agents_per_round=10, seed=20261223)

    print(f"Precomputing deterministic buggy pytest outputs for {args.rounds * 10} tasks...", flush=True)
    t_pre = time.perf_counter()
    buggy_errors = precompute_buggy_errors(schedule)
    print(f"Precomputed {len(buggy_errors)} buggy failures in {time.perf_counter() - t_pre:.1f}s.", flush=True)

    print(f"Loading model {args.model_path.name} (threads={args.threads})...", flush=True)
    t_load = time.perf_counter()
    llm = Llama(
        model_path=str(args.model_path),
        n_ctx=2048,
        n_threads=args.threads,
        n_threads_batch=args.threads,
        verbose=False,
    )
    print(f"Model loaded in {time.perf_counter() - t_load:.2f}s.", flush=True)

    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    for arm in arms:
        run_arm(arm, llm, schedule, buggy_errors, args.out_dir)

    print("\nALL ARMS COMPLETED.", flush=True)

if __name__ == "__main__":
    main()
