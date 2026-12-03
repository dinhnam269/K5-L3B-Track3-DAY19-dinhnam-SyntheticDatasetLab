"""Sinh dữ liệu bằng cách cho các policy chạy nhiều lượt trong SchedulingEnv và lọc qua verifier."""

from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path
from typing import Any

from env import SchedulingEnv


def run_random_policy(env: SchedulingEnv, obs: dict[str, Any], rng: random.Random) -> None:
    """Chọn ngẫu nhiên (slot, room) trong miền cho phép của từng task rồi nộp."""
    tasks = list(obs["tasks"])
    rng.shuffle(tasks)
    for t in tasks:
        slot = rng.choice(t["allowed_slots"])
        room = rng.choice(t["allowed_rooms"])
        env.step(("assign", t["task_id"], slot, room))
    env.step(("submit",))


def run_greedy_policy(env: SchedulingEnv, obs: dict[str, Any], rng: random.Random) -> None:
    """Gán tham lam từng task vào (slot, room) còn trống đầu tiên, có đảo thứ tự ngẫu nhiên."""
    tasks = list(obs["tasks"])
    rng.shuffle(tasks)
    occupied: set[tuple[int, str]] = set()
    room_counts: dict[str, int] = {r: 0 for r in obs["rooms"]}
    max_per_room = obs["max_tasks_per_room"]

    for t in tasks:
        candidates = [
            (s, r)
            for s in t["allowed_slots"]
            for r in t["allowed_rooms"]
        ]
        rng.shuffle(candidates)
        chosen = None
        for s, r in candidates:
            if (s, r) not in occupied and room_counts[r] < max_per_room:
                chosen = (s, r)
                break
        if chosen is None:
            chosen = candidates[0]
        occupied.add(chosen)
        room_counts[chosen[1]] += 1
        env.step(("assign", t["task_id"], chosen[0], chosen[1]))
    env.step(("submit",))


def run_repair_policy(env: SchedulingEnv, obs: dict[str, Any], rng: random.Random) -> None:
    """Ưu tiên task ít lựa chọn trước, sau đó thử sửa ngẫu nhiên tối đa vài bước nếu còn lỗi."""
    tasks = sorted(
        obs["tasks"],
        key=lambda t: (len(t["allowed_slots"]) * len(t["allowed_rooms"]), rng.random()),
    )
    occupied: set[tuple[int, str]] = set()
    room_counts: dict[str, int] = {r: 0 for r in obs["rooms"]}
    max_per_room = obs["max_tasks_per_room"]
    task_map = {t["task_id"]: t for t in obs["tasks"]}

    for t in tasks:
        candidates = [(s, r) for s in t["allowed_slots"] for r in t["allowed_rooms"]]
        candidates.sort(key=lambda sr: (sr[0], rng.random()))
        chosen = None
        for s, r in candidates:
            if (s, r) not in occupied and room_counts[r] < max_per_room:
                chosen = (s, r)
                break
        if chosen is None:
            chosen = candidates[0]
        occupied.add(chosen)
        room_counts[chosen[1]] += 1
        env.step(("assign", t["task_id"], chosen[0], chosen[1]))

    # Thử sửa tối đa 6 lần nếu chưa đạt
    for _ in range(6):
        if env.steps >= env.max_steps - 1:
            break
        check = env.verify()
        if check["verdict"] == "PASS":
            break
        pick = rng.choice(list(task_map.values()))
        new_slot = rng.choice(pick["allowed_slots"])
        new_room = rng.choice(pick["allowed_rooms"])
        env.step(("assign", pick["task_id"], new_slot, new_room))

    env.step(("submit",))


POLICIES = {
    "random": run_random_policy,
    "greedy": run_greedy_policy,
    "repair": run_repair_policy,
}


def categorize_reason(reason: str) -> str:
    if reason.startswith("Trùng phòng"):
        return "trung_phong_slot"
    if reason.startswith("Vi phạm thứ tự"):
        return "sai_thu_tu_precedence"
    if "vượt giới hạn" in reason:
        return "vuot_gioi_han_phong"
    if reason.startswith("Thiếu task"):
        return "thieu_task"
    return "khac"


def main() -> None:
    out_dir = Path("dataset")
    out_dir.mkdir(exist_ok=True)

    num_task_seeds = 30
    k_runs_per_policy = 4

    accepted_records: list[dict[str, Any]] = []
    rejected_records: list[dict[str, Any]] = []
    policy_counts: dict[str, dict[str, int]] = {
        name: {"total": 0, "pass": 0, "fail": 0} for name in POLICIES
    }
    reason_counter: Counter[str] = Counter()
    mixed_task_seeds = 0

    for task_seed in range(num_task_seeds):
        seed_verdicts: set[str] = set()
        for policy_name, policy_fn in POLICIES.items():
            for run_idx in range(k_runs_per_policy):
                run_seed = task_seed * 1000 + list(POLICIES.keys()).index(policy_name) * 100 + run_idx
                rng = random.Random(run_seed)
                env = SchedulingEnv(max_steps=25)
                obs = env.reset(seed=task_seed)

                policy_fn(env, obs, rng)
                result = env.verify()
                verdict = result["verdict"]
                seed_verdicts.add(verdict)

                record = {
                    "run_id": f"seed{task_seed}_{policy_name}_r{run_idx}",
                    "task_seed": task_seed,
                    "run_seed": run_seed,
                    "policy": policy_name,
                    "problem": {
                        "num_slots": obs["num_slots"],
                        "rooms": obs["rooms"],
                        "tasks": obs["tasks"],
                        "precedence": obs["precedence"],
                        "max_tasks_per_room": obs["max_tasks_per_room"],
                    },
                    "trajectory": env.trajectory,
                    "final_assignments": {k: list(v) for k, v in env.assignments.items()},
                    "verdict": verdict,
                    "reasons": result["reasons"],
                }

                policy_counts[policy_name]["total"] += 1
                if verdict == "PASS":
                    policy_counts[policy_name]["pass"] += 1
                    accepted_records.append(record)
                else:
                    policy_counts[policy_name]["fail"] += 1
                    rejected_records.append(record)
                    for r in result["reasons"]:
                        reason_counter[categorize_reason(r)] += 1

        if seed_verdicts == {"PASS", "FAIL"}:
            mixed_task_seeds += 1

    accepted_path = out_dir / "accepted.jsonl"
    rejected_path = out_dir / "rejected.jsonl"
    stats_path = out_dir / "stats.json"

    with accepted_path.open("w", encoding="utf-8") as f:
        for rec in accepted_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    with rejected_path.open("w", encoding="utf-8") as f:
        for rec in rejected_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    total_runs = len(accepted_records) + len(rejected_records)
    stats = {
        "num_task_seeds": num_task_seeds,
        "k_runs_per_policy": k_runs_per_policy,
        "total_runs": total_runs,
        "accepted_count": len(accepted_records),
        "rejected_count": len(rejected_records),
        "pass_rate": round(len(accepted_records) / total_runs, 4) if total_runs else 0.0,
        "mixed_task_seeds": mixed_task_seeds,
        "by_policy": policy_counts,
        "failure_reason_counts": dict(reason_counter),
    }

    with stats_path.open("w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
