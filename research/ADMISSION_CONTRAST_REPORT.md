# AS-SIGNAL-02: Tách chi phí detector và ý nghĩa tín hiệu

[Đề cương khóa trước](ADMISSION_CONTRAST_LOCK.md) · [Dữ liệu thô, thống kê và khoảng bootstrap](results/admission_contrast/).

Phép thử worker thật với lỗi nhận việc được tiêm cục bộ, không phải sự cố sản xuất. Probe của luồng điều khiển gọi cùng hàm kiểm tra nhận việc như công việc bình thường; trả một bit quan sát được từ worker. Không có quyền truy cập trực tiếp vào mốc lỗi hay nhãn kịch bản ở bộ lập lịch. Nhánh không bật detector không tạo luồng và không gọi probe, hai nhánh terminal có cùng quy tắc lập lịch. Hai nhánh dùng tín hiệu đọc chung giao thức, tách cảnh báo im lặng khỏi trả lời từ chối; do các run riêng, không khẳng định chuỗi timestamp quan sát giống hệt nhau. Cả hai chỉ đóng miền khi job báo terminal. Chi phí CPU bao gồm cả luồng probe và điều phối; đồng hồ CPU tiến trình con lấy mốc ở gần khi báo ready, không cộng chi phí khởi động Python.

Cơ chế từ chối đơn giản; vì probe và job đọc cùng cổng giả lập, độ nhạy ở đây không suy rộng ra hệ có nghẽn mạng, trạng thái trễ, từ chối theo loại việc, xác nhận sai, crash hoặc lỗi tương quan. Điều này chỉ kiểm tra được giá trị của trạng thái chấp nhận công việc có thể quan sát, không phát minh detector. [Chen–Toueg–Aguilera](https://doi.org/10.1109/TC.2002.1004595) đã nghiên cứu độ trễ và sai cảnh báo; [Brown–Smith–Sun](https://doi.org/10.1287/opre.1090.0796) đã có nới lỏng thông tin. Giá trị nghiên cứu nên là điều kiện ứng dụng rõ ràng và đánh đổi CPU/P95, không giải thích heartbeat là novelty. P95 trong bảng là thời gian thật; kết quả 18/18/15 của audit trước là tick mô phỏng, không gộp.

## Tái lập
```sh
python -m research.admission_contrast /tmp/AS-SIGNAL-02.jsonl
python -m research.admission_contrast_summary /tmp/AS-SIGNAL-02.jsonl
python scripts/build_bundle.py
python -m unittest discover -s tests -q
```

Hai bộ tiêu chí của AS-SIGNAL-01 không thay đổi. Chưa xác nhận thực nghiệm trên DAG độc lập/worker khác, nên chưa đủ điều kiện nộp Applied Sciences hoặc merge. Dữ liệu Availability Statement khi nộp nên trỏ tới phiên bản bất biến; [hướng dẫn tạp chí](https://www.mdpi.com/journal/applsci/instructions).

## Kết quả pilot

| Nhánh | P95 lỗi (ms) | P95 no-fault (ms) | CPU (s) |
|---|---:|---:|---:|
| off | 56.07 | 50.37 | 4.887 |
| on | 86.90 | 51.62 | 5.492 |
| union | 66.43 | 51.11 | 5.326 |
| explicit | 54.08 | 50.68 | 5.236 |

Bật probe so với tắt (chính sách terminal giữ nguyên): thay đổi CPU +12.39% (bootstrap mô tả 95% +3.96% đến +22.33%).
Thống kê nhầm/bỏ tại onset+8 ms theo từng trạng thái nằm trong summary.json. Mẫu khỏe và chậm không được gộp trong ma trận; P95 no-fault có cả hai.
**Cổng pilot: không đạt. Không mở J90/J120.**
