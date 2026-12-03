"""Environment xếp lịch công việc vào phòng và khung giờ có ràng buộc."""

from __future__ import annotations

import copy
import random
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    allowed_slots: tuple[int, ...]
    allowed_rooms: tuple[str, ...]


@dataclass
class SchedulingProblem:
    seed: int
    num_slots: int
    rooms: tuple[str, ...]
    tasks: tuple[TaskSpec, ...]
    precedence: tuple[tuple[str, str], ...]
    max_tasks_per_room: int


class SchedulingEnv:
    """Environment dạng state + action + reset + verify cho bài toán xếp lịch."""

    def __init__(self, max_steps: int = 30) -> None:
        self.max_steps = max_steps
        self.problem: SchedulingProblem | None = None
        self.assignments: dict[str, tuple[int, str]] = {}
        self.trajectory: list[dict[str, Any]] = []
        self.done: bool = False
        self.steps: int = 0

    def reset(self, seed: int) -> dict[str, Any]:
        """Khởi tạo bài toán mới theo seed (đảm bảo luôn có nghiệm hợp lệ)."""
        rng = random.Random(seed)
        num_slots = 4 if seed % 2 == 0 else 5
        rooms = ("R1", "R2")
        num_tasks = 5 if seed % 3 != 0 else 6
        max_per_room = 3 if num_tasks == 5 else 4

        # Thử sinh tối đa 50 biến thể từ cùng seed cho đến khi có ít nhất 1 nghiệm
        problem: SchedulingProblem | None = None
        for _ in range(50):
            tasks: list[TaskSpec] = []
            for i in range(1, num_tasks + 1):
                tid = f"T{i}"
                k_slots = rng.randint(2, num_slots - 1)
                allowed_slots = tuple(sorted(rng.sample(range(num_slots), k_slots)))
                if rng.random() < 0.7:
                    allowed_rooms = rooms
                else:
                    allowed_rooms = (rng.choice(rooms),)
                tasks.append(TaskSpec(tid, allowed_slots, allowed_rooms))

            # Sinh 2-3 ràng buộc thứ tự không tạo chu trình (u < v theo chỉ số)
            all_pairs = [
                (f"T{i}", f"T{j}")
                for i in range(1, num_tasks + 1)
                for j in range(i + 1, num_tasks + 1)
            ]
            num_prec = rng.randint(2, min(4, len(all_pairs)))
            precedence = tuple(sorted(rng.sample(all_pairs, num_prec)))

            candidate = SchedulingProblem(
                seed=seed,
                num_slots=num_slots,
                rooms=rooms,
                tasks=tuple(tasks),
                precedence=precedence,
                max_tasks_per_room=max_per_room,
            )
            if solve_reference(candidate) is not None:
                problem = candidate
                break

        # Fallback an toàn nếu random chưa trúng cấu hình có nghiệm
        if problem is None:
            tasks = [
                TaskSpec(f"T{i}", tuple(range(num_slots)), rooms)
                for i in range(1, num_tasks + 1)
            ]
            problem = SchedulingProblem(
                seed=seed,
                num_slots=num_slots,
                rooms=rooms,
                tasks=tuple(tasks),
                precedence=(("T1", "T2"), ("T2", "T3")),
                max_tasks_per_room=max_per_room,
            )

        self.problem = problem
        self.assignments = {}
        self.trajectory = []
        self.done = False
        self.steps = 0
        return self.observation()

    def observation(self) -> dict[str, Any]:
        assert self.problem is not None
        return {
            "seed": self.problem.seed,
            "num_slots": self.problem.num_slots,
            "rooms": list(self.problem.rooms),
            "tasks": [
                {
                    "task_id": t.task_id,
                    "allowed_slots": list(t.allowed_slots),
                    "allowed_rooms": list(t.allowed_rooms),
                }
                for t in self.problem.tasks
            ],
            "precedence": [list(p) for p in self.problem.precedence],
            "max_tasks_per_room": self.problem.max_tasks_per_room,
            "assignments": {k: list(v) for k, v in self.assignments.items()},
            "steps": self.steps,
            "done": self.done,
        }

    def step(self, action: tuple[Any, ...]) -> tuple[dict[str, Any], bool, dict[str, Any]]:
        """Thực hiện một hành động: ('assign', tid, slot, room), ('remove', tid), hoặc ('submit',)."""
        if self.problem is None:
            raise RuntimeError("Cần gọi reset(seed) trước khi step().")
        if self.done:
            return self.observation(), True, {"error": "Episode đã kết thúc."}

        self.steps += 1
        info: dict[str, Any] = {"ok": True}
        kind = action[0] if action else None

        if kind == "assign" and len(action) == 4:
            _, tid, slot, room = action
            self.assignments[tid] = (slot, room)
        elif kind == "remove" and len(action) == 2:
            _, tid = action
            self.assignments.pop(tid, None)
        elif kind == "submit":
            self.done = True
        else:
            info = {"ok": False, "error": f"Action không hợp lệ: {action!r}"}

        if self.steps >= self.max_steps:
            self.done = True

        self.trajectory.append(
            {
                "step": self.steps,
                "action": list(action),
                "assignments_count": len(self.assignments),
                "info": info,
            }
        )
        return self.observation(), self.done, info

    def verify(self, candidate_assignments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Chấm PASS hoặc FAIL kèm danh sách lý do cụ thể."""
        if self.problem is None:
            raise RuntimeError("Cần gọi reset(seed) trước khi verify().")

        target = self.assignments if candidate_assignments is None else candidate_assignments
        reasons: list[str] = []

        if not isinstance(target, dict):
            return {"verdict": "FAIL", "reasons": ["Dữ liệu lịch nộp không phải dict."]}

        task_map = {t.task_id: t for t in self.problem.tasks}
        required_ids = set(task_map.keys())
        given_ids = set(target.keys())

        missing = sorted(required_ids - given_ids)
        extra = sorted(given_ids - required_ids)
        if missing:
            reasons.append(f"Thiếu task chưa xếp: {missing}")
        if extra:
            reasons.append(f"Chứa task không có trong đề: {extra}")

        occupied: dict[tuple[int, str], str] = {}
        room_counts: dict[str, int] = {r: 0 for r in self.problem.rooms}
        parsed: dict[str, tuple[int, str]] = {}

        for tid, val in target.items():
            if tid not in task_map:
                continue
            if not isinstance(val, (tuple, list)) or len(val) != 2:
                reasons.append(f"{tid}: giá trị gán phải là (slot, room), nhận {val!r}")
                continue
            slot, room = val[0], val[1]

            # Chặn bool vì isinstance(True, int) == True trong Python
            if type(slot) is not int:
                reasons.append(f"{tid}: slot phải là int chuẩn, nhận {type(slot).__name__}")
                continue
            if type(room) is not str:
                reasons.append(f"{tid}: room phải là str, nhận {type(room).__name__}")
                continue

            spec = task_map[tid]
            if slot not in spec.allowed_slots:
                reasons.append(f"{tid}: slot {slot} không nằm trong {list(spec.allowed_slots)}")
            if room not in spec.allowed_rooms:
                reasons.append(f"{tid}: room {room!r} không nằm trong {list(spec.allowed_rooms)}")

            key = (slot, room)
            if key in occupied:
                reasons.append(f"Trùng phòng {room} ở slot {slot} giữa {occupied[key]} và {tid}")
            else:
                occupied[key] = tid

            if room in room_counts:
                room_counts[room] += 1
            parsed[tid] = (slot, room)

        for u, v in self.problem.precedence:
            if u in parsed and v in parsed:
                if not (parsed[u][0] < parsed[v][0]):
                    reasons.append(
                        f"Vi phạm thứ tự {u} < {v}: {u} ở slot {parsed[u][0]}, {v} ở slot {parsed[v][0]}"
                    )

        for room, count in room_counts.items():
            if count > self.problem.max_tasks_per_room:
                reasons.append(
                    f"Phòng {room} có {count} task, vượt giới hạn {self.problem.max_tasks_per_room}"
                )

        return {
            "verdict": "PASS" if not reasons else "FAIL",
            "reasons": reasons,
        }


def solve_reference(problem: SchedulingProblem) -> dict[str, tuple[int, str]] | None:
    """Lời giải tham chiếu bằng backtracking để kiểm chứng bài toán có nghiệm."""
    tasks = sorted(
        problem.tasks,
        key=lambda t: len(t.allowed_slots) * len(t.allowed_rooms),
    )
    assigned: dict[str, tuple[int, str]] = {}
    occupied: set[tuple[int, str]] = set()
    room_counts: dict[str, int] = {r: 0 for r in problem.rooms}

    def is_consistent(tid: str, slot: int) -> bool:
        for u, v in problem.precedence:
            if u == tid and v in assigned and not (slot < assigned[v][0]):
                return False
            if v == tid and u in assigned and not (assigned[u][0] < slot):
                return False
        return True

    def backtrack(idx: int) -> bool:
        if idx == len(tasks):
            return True
        spec = tasks[idx]
        for slot in spec.allowed_slots:
            for room in spec.allowed_rooms:
                if (slot, room) in occupied:
                    continue
                if room_counts[room] >= problem.max_tasks_per_room:
                    continue
                if not is_consistent(spec.task_id, slot):
                    continue
                assigned[spec.task_id] = (slot, room)
                occupied.add((slot, room))
                room_counts[room] += 1
                if backtrack(idx + 1):
                    return True
                room_counts[room] -= 1
                occupied.remove((slot, room))
                del assigned[spec.task_id]
        return False

    if backtrack(0):
        return copy.deepcopy(assigned)
    return None
