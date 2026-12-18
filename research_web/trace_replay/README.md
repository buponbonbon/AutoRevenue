# Trace Replay Lab

Mở `index.html` bằng trình duyệt sau khi đặt cùng thư mục với `style.css`, `replay.js`, `data.js`. Không cần cài đặt, tài khoản, backend hoặc mạng. Có thể phục vụ nguyên bốn tệp bằng static hosting do bạn quản lý; bản này chưa xuất bản lên Internet.

- Ca phát lại và thanh thời gian chỉ tô sáng bằng chứng đã xuất hiện trước mốc đang xem.
- Bật/tắt log, tiến độ và DAG để so cùng một ca; bỏ DAG là ablation, không phải hành vi an toàn.
- Nút “Hiện nhãn đối chiếu” chỉ mở nhãn thí nghiệm. Quy tắc không dùng nhãn.
- Khuyến nghị chỉ là mô phỏng; giao diện không chạy tác vụ, không upload, không lưu gì và không liên hệ worker.
- Tất cả ca là tổng hợp từ process CPU cục bộ. Tick DAG không phải mili giây. Sai số khuyến nghị dùng proxy đã khóa, không phải thay đổi P95 workflow.

Tái lập từ repo:
```sh
python -m research.multisource_replay capture /tmp/as-replay-new.jsonl
python -m research.multisource_replay report /tmp/as-replay-new.jsonl
python -m research.render_multisource_replay /tmp/as-replay-new.jsonl research_web/trace_replay/data.js
```
Khi kiểm tra kết quả chính, dùng các trace gốc đã lưu; thời gian chạy lại có thể thay đổi.

## Đọc quyết định bật tín hiệu

Mở mục “Có nên bật tín hiệu lỗi sớm?”. Nút chọn tách bằng chứng đo ghép cặp AS-CONFIRM-01 khỏi nhãn proxy của trace replay. Chế độ AS-CONFIRM-01 áp nguyên các ngưỡng 5% P95 / 3% CPU và healthy P95 cho bố trí đã đo; chế độ proxy không đưa ra khuyến nghị bật/tắt. Bài tập đọc có đáp án, chưa có thử nghiệm người dùng. Mọi nội dung chạy tại chỗ.
