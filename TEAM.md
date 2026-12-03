# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1 người · lớp `L3B`.

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `dinhnam`
- Lớp: `L3B`
- Nơi nộp: repo hiện tại (`env.py`, `red_team.py`, `generate_dataset.py`, `verify_dataset.py`, `dataset/`, `README.md`)
- Task nhóm chọn: Xếp lịch công việc vào phòng và khung giờ có ràng buộc (`SchedulingEnv`)

## Thành viên

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Nguyễn Đình Nam | 2A202603797 | Cá nhân (làm toàn bộ Phần 1 và Phần 2) |
|   2 |           |      |     |
|   3 |           |      |     |

## Cá nhân

## NguyenDinhNam-2A202603797

### Phần việc phụ trách

Làm cá nhân cả hai phần:
- Phần 1 (environment, verifier, red-team): `env.py`, `red_team.py`.
- Phần 2 (sinh, chấm, lọc, kiểm tra số liệu): `generate_dataset.py`, `verify_dataset.py`, `dataset/*`, `README.md`.

### Đóng góp cụ thể

- Thiết kế `SchedulingEnv` với `reset(seed)`, `step(action)` và `verify()`, có `solve_reference` bằng backtracking để bảo đảm đề nào sinh ra cũng có nghiệm.
- Verifier kiểm tra đủ 5 nhóm điều kiện (đủ task và đúng kiểu `int`/`str`, đúng miền slot/room cho phép, không trùng phòng ở cùng slot, đúng thứ tự `precedence`, không vượt quá giới hạn task mỗi phòng).
- Thử lừa verifier qua `red_team.py`: phát hiện verifier ngây thơ dễ lọt ca nộp lịch rỗng `{}`, nộp thiếu task cuối, và dùng `bool` (`True`/`False`) thay `int`; đã vá bằng cách kiểm tra tập `required_ids` và dùng `type(slot) is int`.
- Sinh 360 lượt chạy (30 seed × 3 policy × 4 lượt), giữ 42 mẫu PASS (`dataset/accepted.jsonl`) và loại 318 mẫu FAIL kèm lý do cụ thể (`dataset/rejected.jsonl`). Ghi nhận phần chưa chạy được với LLM thật do môi trường offline không có API key/local model.
- Có sử dụng AI coding assistant để hỗ trợ viết code mẫu và kiểm tra lại kịch bản test.

### Bằng chứng

- File code & dữ liệu: `env.py`, `red_team.py`, `generate_dataset.py`, `verify_dataset.py`, `dataset/accepted.jsonl`, `dataset/rejected.jsonl`, `dataset/stats.json`.
- Lệnh chạy lại để kiểm chứng toàn bộ kết quả và đếm lại số liệu:
  - `python3 red_team.py`
  - `python3 generate_dataset.py`
  - `python3 verify_dataset.py`
