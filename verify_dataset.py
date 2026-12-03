"""Kiểm tra lại toàn bộ dataset đã lưu bằng cách chạy lại verifier trên từng bản ghi."""

from __future__ import annotations

import json
from pathlib import Path
from env import SchedulingEnv


def check_file(path: Path, expected_verdict: str) -> tuple[int, int]:
    count = 0
    mismatches = 0
    env = SchedulingEnv()
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            count += 1
            env.reset(seed=rec["task_seed"])
            # Chuyển list [slot, room] từ JSON về tuple (slot, room) cho đúng kiểu int/str
            assignments = {k: (v[0], v[1]) for k, v in rec["final_assignments"].items()}
            res = env.verify(assignments)
            if res["verdict"] != expected_verdict:
                mismatches += 1
                print(f"Lệch ở {rec['run_id']}: kỳ vọng {expected_verdict}, thực tế {res}")
    return count, mismatches


def main() -> None:
    acc_count, acc_mis = check_file(Path("dataset/accepted.jsonl"), "PASS")
    rej_count, rej_mis = check_file(Path("dataset/rejected.jsonl"), "FAIL")
    total = acc_count + rej_count
    print(f"Tổng số lượt đọc từ JSONL: {total}")
    print(f"Số mẫu PASS (accepted.jsonl): {acc_count} (lệch: {acc_mis})")
    print(f"Số mẫu FAIL (rejected.jsonl): {rej_count} (lệch: {rej_mis})")
    if acc_mis or rej_mis:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
