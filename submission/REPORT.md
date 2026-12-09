# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | Mode `mock`, 0 USD, 0 lượt gọi mạng. Model ghi trong trace là `qwen/qwen3-coder-30b-a3b-instruct` (model mock). Không chạy live. |
| Lý do chọn ngưỡng trước val | Khóa PREREG trước khi chạy val, lấy giá trị mẫu của template (đều nằm trong khoảng cho phép). `min_net_gain = 4` (4 cặp = +10 pp trên 40 cặp): đủ cao để không coi nhiễu 1–3 cặp là cải thiện. `max_broken = 2`: cho phép tối đa 2 bài bị làm hỏng khi tăng ròng vẫn đủ. `max_protected_broken = 0` và `max_critical = 0` cố định: không làm hỏng bài protected, không lỗi chạy nghiêm trọng. `max_token_increase_pct = 20`: chặn cải thiện bằng cách nhồi context. `require_significance = false`, `alpha = 0.10`: báo p và CI nhưng không dùng p làm ngưỡng. |
| Provenance điểm tự chấm | `results/score_public.json` ghi commit `84c3f6a` (CP5), là commit `evaluate.py` đo trên bản sao của repo. Commit nộp cuối là HEAD của nhánh `lab-t3d23`. Hai SHA khác nhau vì sau CP5 chỉ thêm báo cáo, phản tư, cache và bằng chứng probe; không đổi `starter/`, `tests/`, `docs/`, `tools/`, `harness/`, `evaluator/`, `run.py` hay `evaluate.py`. Cả hai commit đều có trong lịch sử Git. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không. Ứng viên sinh từ `propose` (mock) với `submission/idea.json`; `used_example = false`, `edited_by_human = false`. Không sửa ứng viên sau khi khóa và sau khi xem kết quả val. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 977985445af7716337bae498dd1a9d18ab2773811e218dc39b6ba8840e767fb8 |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 10.0 pp |
| Dự đoán Δtoken | 12.0 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 15 / 10 / 5 / 10 |
| Hồi quy protected | 1 |
| Δpass | 12,50 pp |
| McNemar exact p | 0,3018 |
| Khoảng tin cậy 90 % | -2,50 đến 27,50 pp |
| Δtoken | 10,75 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Câu duy nhất: “Before batching, validate the input: an empty sequence or a nonpositive size must raise ValueError, as the issue requires. Keep the final partial batch and the public signature (items, size=11).” Căn cứ là `tasks/dev/dev-chunk-*/issue.md` (yêu cầu “Reject empty input and nonpositive size”, “keep the final partial batch”, chữ ký `(items, size=11)`). Bằng chứng: dev-chunk-50ce085b3a, dev-chunk-5a0b7d48d0, dev-chunk-f227677edf đều qua test công khai nhưng trượt tag `edge_empty` ở evaluator (`results/runs/v0-dev.jsonl`). Prompt v0 không có quy tắc nào cho chunk. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | REJECT. `b − c = 5` so với `min_net_gain = 4`: đạt. `c = 5` so với `max_broken = 2`: trượt. `c_protected = 1` so với `max_protected_broken = 0`: trượt. `critical = 0` so với `max_critical = 0`: đạt. Δtoken 10,75 % so với 20 %: đạt. `require_significance = false` nên p = 0,3018 chỉ để báo cáo. Hai lý do trượt đều có trong `results/gate_report.json`. |
| Δpass và Δtoken: dự đoán so với đo thật | Δpass: dự đoán +10 pp (tương đương khoảng 4 bài val), đo +12,5 pp, lệch +2,5 pp. Δtoken: dự đoán +12 %, đo +10,75 %, lệch −1,25 pp. Dự đoán Δtoken lấy từ ước lượng 48 token thêm vào prompt trên khoảng 405 token mỗi tác vụ. Dự đoán Δpass chỉ tính phần sửa chunk, nên không tính được 5 hồi quy ở họ khác. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | **b = 10:** chunk 5/5 (trong đó val-chunk-89d0ae5397 là protected), merge_config 1 (val-merge-config-ab1d9cd77f), normalize_name 1 (val-normalize-name-9e8f1ddaab), paginate 1 (val-paginate-2f5a39369a), parse_ts 1 (val-parse-ts-8ddd7cdd5c), round_money 1 (val-round-money-a9c0827bec). **c = 5:** merge_config 1 (val-merge-config-47b56aaf6e, **protected**), normalize_name 2 (val-normalize-name-af7c3eb6af, val-normalize-name-c8e7363539), paginate 1 (val-paginate-5fb5a41903), round_money 1 (val-round-money-07efdb38e6). Họ dedupe và moving_average (cũng trượt cả 3 tác vụ dev) không đổi: 0/5 trước và sau. Lesson chỉ nhắm chunk nhưng hồi quy nằm ở 4 họ khác. Nguyên nhân chưa kiểm chứng; đây là quan sát từ JSON, không phải kết luận về cơ chế của mock. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | 40 cặp, mỗi họ 5 bài, 8 bài protected. Δpass 12,5 pp chỉ là 5 bài đổi ròng; CI 90 % [−2,5; 27,5] chứa 0, nên chưa chắc chắn. Ứng viên được chọn từ cụm dev rồi mới đo val, nên val không còn độc lập hoàn toàn. Chỉ một lần chạy trên mock, tác vụ tự sinh, kết quả chỉ đúng cho lượt này. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | CHƯA ĐO. Giảng viên đo sau freeze trên v0 và ứng viên đã khóa (`results/FREEZE.json`, ACTIVE = v0, `candidate_hash` = 977985…). |
| Bước tiếp theo và cách kiểm chứng | Không sửa ứng viên này trên workspace (val đã dùng để quyết định). Hướng tiếp theo: viết lesson hẹp hơn, nêu rõ chỉ áp cho chunk, và kiểm trên dev trước. Sau đó đo lại trên tập mới, không dùng lại val này, để tránh winner's curse. Điều kiện đạt: c ≤ 2, c_protected = 0, và không có hồi quy ở merge_config (protected). |
