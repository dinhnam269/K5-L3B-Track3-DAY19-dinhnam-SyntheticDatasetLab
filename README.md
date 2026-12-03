# LAB 19 · Xếp lịch phòng họp có ràng buộc

Bài làm cá nhân (1 người). Mình chọn bài toán xếp lịch công việc vào phòng và khung giờ vì đây là dạng bài dễ viết verifier chấm bằng code, không bị cảm tính, mà độ khó cũng vừa tầm để lúc đúng lúc sai.

## 1. Environment và verifier

Code nằm trong [env.py](env.py). Mỗi lần gọi `reset(seed)`, bài toán sinh ra 5 hoặc 6 công việc (`T1..T5` hoặc `T1..T6`), 2 phòng (`R1`, `R2`), 4 hoặc 5 khung giờ (`0..3` hoặc `0..4`), kèm 2 đến 4 ràng buộc thứ tự kiểu `T1 < T2` (T1 phải làm trước T2) và giới hạn số việc tối đa trên mỗi phòng. Để tránh tình trạng đề bị vô nghiệm giống bài đong nước 6L–9L, hàm `reset(seed)` chạy thử trước một bộ giải backtracking (`solve_reference`), nếu sinh trúng đề không giải được thì tự đổi cấu hình theo cùng seed cho tới khi chắc chắn có nghiệm.

Agent tương tác qua `step(action)` với 3 hành động: `("assign", tid, slot, room)`, `("remove", tid)` và `("submit",)`.

Hàm `verify()` chấm PASS hoặc FAIL dựa trên 5 kiểm tra:
1. Đúng kiểu dữ liệu (`type(slot) is int` để không dính `bool`, `room` là `str`), không thiếu task nào và không có task lạ.
2. `slot` và `room` phải nằm trong danh sách cho phép của từng task.
3. Không có 2 task cùng phòng ở cùng một slot.
4. Giữ đúng toàn bộ ràng buộc thứ tự `slot[u] < slot[v]`.
5. Không phòng nào vượt quá số lượng task tối đa.

## 2. Thử lừa verifier

Trước khi chạy sinh dữ liệu, mình viết sẵn [red_team.py](red_team.py) để so sánh verifier ngây thơ ban đầu (chỉ duyệt qua những task được nộp để check trùng phòng và thứ tự) với bản đã vá trong `env.py`:

| Ca thử | Verifier cũ | Bản đã vá | Ghi chú |
|---|---|---|---|
| Nộp lịch rỗng `{}` | PASS | FAIL | Bản cũ không lặp qua task nào nên cho qua; bản mới báo thiếu toàn bộ task. |
| Bỏ sót task cuối | PASS | FAIL | Bản mới đối chiếu đủ tập task yêu cầu. |
| Truyền `bool` (`True`/`False`) thay cho `int` | PASS | FAIL | Python coi `isinstance(True, int)` là đúng; đổi sang `type(slot) is int` để chặn. |
| Đẩy 1 task ra `slot = 99` | FAIL | FAIL | Bị chặn ở bước kiểm tra miền `allowed_slots`. |
| Chèn thêm `T_FAKE` | FAIL | FAIL | Bị báo thừa task không có trong đề. |
| Lời giải từ `solve_reference` | PASS | PASS | Đảm bảo không chặn nhầm bài đúng. |

## 3. Sinh, chấm và lọc dữ liệu

Vì máy làm bài không gắn API key hay chạy local LLM, mình cho 3 policy cơ bản chạy trực tiếp trong environment qua [generate_dataset.py](generate_dataset.py): `random` (chọn bừa trong miền hợp lệ), `greedy` (gán lần lượt chỗ còn trống nhưng không quay lui), và `repair` (ưu tiên task ít lựa chọn trước rồi thử sửa tối đa 6 bước nếu chưa đạt).

Chạy 30 task seed (`0..29`), mỗi policy 4 lượt/seed, tổng cộng **360 lượt**:
- Giữ lại (PASS): **42 lượt** (11.67%), lưu trong [dataset/accepted.jsonl](dataset/accepted.jsonl).
- Bị loại (FAIL): **318 lượt**, lưu trong [dataset/rejected.jsonl](dataset/rejected.jsonl).
- Trong 30 seed, có **20 seed** xuất hiện cả PASS lẫn FAIL (độ khó nằm ở giữa, không bị toàn thắng hay toàn thua).

Kết quả theo từng policy:
- `random`: 5 / 120 PASS
- `greedy`: 16 / 120 PASS
- `repair`: 21 / 120 PASS

Các lỗi bị loại (một lượt fail có thể dính nhiều lỗi cùng lúc): sai thứ tự `precedence` (530 lần), trùng phòng cùng slot (250 lần), vượt giới hạn phòng (65 lần).

Ví dụ mẫu bị loại trong `dataset/rejected.jsonl`:
- `seed0_random_r0` (FAIL): `['Trùng phòng R1 ở slot 3 giữa T3 và T1', 'Trùng phòng R1 ở slot 3 giữa T3 và T6']`
- `seed0_random_r1` (FAIL): `['Trùng phòng R1 ở slot 2 giữa T6 và T1', 'Trùng phòng R2 ở slot 1 giữa T4 và T5', 'Vi phạm thứ tự T2 < T6: T2 ở slot 2, T6 ở slot 2']`

## 4. Cách chạy lại và kiểm tra số liệu

```bash
python3 red_team.py
python3 generate_dataset.py
python3 verify_dataset.py
```

Lệnh `verify_dataset.py` đọc trực tiếp từ hai file `.jsonl` và chấm lại toàn bộ 360 bản ghi (0 ca lệch). Thống kê tổng hợp nằm ở [dataset/stats.json](dataset/stats.json).

## 5. Giới hạn còn thiếu

- Chưa chạy với LLM thật (mới chạy bằng 3 policy viết tay để kiểm thử luồng environment, verifier và lọc dữ liệu). Nếu có API hoặc Ollama, chỉ cần thay hàm policy trong `generate_dataset.py` bằng hàm gọi model chọn `action`.
- Quy mô bài toán còn nhỏ (5–6 task, 2 phòng), chưa có ràng buộc thời lượng kéo dài nhiều slot liên tiếp.
- Phần code và tài liệu có sử dụng AI coding assistant hỗ trợ viết khung sườn và kiểm thử.
