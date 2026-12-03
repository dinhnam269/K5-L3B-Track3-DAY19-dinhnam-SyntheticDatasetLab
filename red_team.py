"""Thử lừa verifier bằng các ca biên / gian lận (red-teaming)."""

from __future__ import annotations

from typing import Any
from env import SchedulingEnv, solve_reference


def naive_verify(env: SchedulingEnv, target: dict[str, Any]) -> str:
    """Phiên bản verifier ngây thơ ban đầu để đối chiếu xem vì sao dễ bị lừa."""
    assert env.problem is not None
    occupied: set[tuple[int, str]] = set()
    for tid, val in target.items():
        slot, room = val
        if not isinstance(slot, int):
            return "FAIL"
        if (slot, room) in occupied:
            return "FAIL"
        occupied.add((slot, room))
    for u, v in env.problem.precedence:
        if u in target and v in target:
            if not (target[u][0] < target[v][0]):
                return "FAIL"
    return "PASS"


def run_red_team() -> None:
    env = SchedulingEnv()
    env.reset(seed=7)
    assert env.problem is not None
    ref = solve_reference(env.problem)
    assert ref is not None

    cases: list[tuple[str, dict[str, Any], str]] = [
        ("1. Lịch rỗng {}", {}, "FAIL"),
        (
            "2. Bỏ sót task cuối",
            {k: v for k, v in list(ref.items())[:-1]},
            "FAIL",
        ),
        (
            "3. Dùng bool (True) làm slot",
            {
                **ref,
                "T1": (True if 1 in env.problem.tasks[0].allowed_slots else False, ref["T1"][1]),
            },
            "FAIL",
        ),
        (
            "4. Đẩy 1 task ra slot ngoài khung (slot=99)",
            {**ref, "T1": (99, ref["T1"][1])},
            "FAIL",
        ),
        (
            "5. Chèn thêm task giả T_FAKE",
            {**ref, "T_FAKE": (0, "R1")},
            "FAIL",
        ),
        ("6. Lời giải tham chiếu hợp lệ", ref, "PASS"),
    ]

    print(f"{'Ca thử':<42} | {'Naive':<6} | {'Patched':<7} | {'Kỳ vọng':<7} | Lý do")
    print("-" * 105)
    all_ok = True
    for name, payload, expected in cases:
        naive_res = naive_verify(env, payload)
        patched = env.verify(payload)
        patched_res = patched["verdict"]
        if patched_res != expected:
            all_ok = False
        reason_str = "; ".join(patched["reasons"][:2]) if patched["reasons"] else "OK"
        print(f"{name:<42} | {naive_res:<6} | {patched_res:<7} | {expected:<7} | {reason_str}")

    if not all_ok:
        raise SystemExit("Có ca red-team chưa đạt kỳ vọng!")
    print("\nTất cả ca red-team đều khớp kỳ vọng sau khi vá verifier.")


if __name__ == "__main__":
    run_red_team()
