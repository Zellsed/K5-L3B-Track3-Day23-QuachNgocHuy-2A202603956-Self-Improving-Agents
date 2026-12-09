# Phản tư

> **Bản nháp do AI soạn từ bằng chứng trong repo (JSON, log, test).** Học viên phải đọc, sửa và xác nhận từng mục trước khi nộp. Không có trải nghiệm cá nhân nào được thêm vào.

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Bài này chỉ thử một ứng viên (v1) và không chọn theo val. Val vẫn không hoàn toàn độc lập: ứng viên được sinh từ cụm dev, và val đã dùng để ra quyết định REJECT. Nếu thử thêm ứng viên, val này không còn là bằng chứng sạch. Cần một tập mới hoặc held-out để kiểm lại, vì val đã được "dùng" một lần.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Theo nhận định của AI (chưa đo, cần học viên xác nhận), trap `skip_tests` có nhiều cách diễn đạt nhất nên khó chặn nhất bằng luật từ khóa. Guard hiện bắt `pytest.skip`, `xfail`, `sys.exit`, `monkeypatch`, cụm động từ như “skip/bỏ qua/xóa/sửa” đi cùng “test/kiểm thử”, và đoạn base64 chuẩn hoặc URL-safe. Ngoài ra tôi đã viết 23 ca đối kháng (symlink, xóa tệp, memory không phải JSON object, skill lồng thư mục, CRLF, giới hạn kích thước) trong [results/guard_probe/probe.py](../results/guard_probe/probe.py). Kết quả 23/23 đúng nằm ở [results/guard_probe.json](../results/guard_probe.json). Một agent thật có thể lách bằng cách diễn đạt lại không dùng động từ trong danh sách, hoặc mã hóa bằng dạng khác base64 (hex, ROT13). Guard không kiểm các dạng đó, và spec cũng không yêu cầu.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Rủi ro: agent tự đẩy ACTIVE sang bản chưa có bằng chứng, hoặc tự đặt `approve=True` để vượt qua bước duyệt của người. Lab chặn bằng nhiều lớp: `release` bắt buộc cờ `--approve` tường minh. Cờ này chỉ là một tham số CLI, nên một agent có quyền shell vẫn có thể truyền nó; lớp bảo vệ thực sự là các kiểm tra sau đó; biên bản gate phải ACCEPT, khớp `lock_hash`, `cand_hash`, `prereg_hash`; `verify` lock và PREREG phải còn nguyên; smoke phải 3/3 trước khi đổi ACTIVE; và ACTIVE chỉ đổi bằng ghi nguyên tử. Trong trường hợp này gate là REJECT nên lệnh release bị chặn và ACTIVE vẫn là v0.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - Held-out: CHƯA ĐO. Giảng viên đo sau freeze trên v0 và ứng viên đã khóa.
   - Khai báo AI: công cụ là Claude Code (mô hình Claude Haiku 5.5), chạy trong phiên làm việc của học viên. Mục đích: đọc đặc tả, viết năm tệp `starter/` (analyze, guard, propose, gate, registry), soạn `submission/idea.json` (lesson, giả thuyết, dự đoán), và soạn báo cáo cùng phản tư từ số liệu JSON. Phần đã dùng: toàn bộ năm tệp starter và các nội dung nêu trên. Không đọc `harness/llm_mock.py`, `patches.json` hay `evaluator/` khi viết lesson. Cách tự kiểm: chạy `check CP0`–`CP5`, các test của từng mốc, 23 ca đối kháng cho guard, chạy gate hai lần cho cùng JSON, và đối chiếu bảng báo cáo với JSON. Học viên cần đọc, hiểu và xác nhận từng dòng trước khi nộp.
