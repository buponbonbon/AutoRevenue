# AS-CONFIRM-01 · Báo cáo xác nhận độ chính xác

[Đề cương khóa trước](SIGNAL_CONFIRM_LOCK.md) · [Số đo và nguồn gốc](results/signal_confirm/) · [Tiêu chí phát hành/bản thảo](APPLIED_SCIENCES_PROTOCOL.md).

**Kết luận:** Loại trừ lợi ích P95 từ 5% trở lên trong bố trí đã khóa. Không suy rộng sang mọi workflow hay mọi tín hiệu lỗi.

## Endpoint và đối chứng

128 DAG tổng hợp độc lập với pilot cũ, chia đều bốn họ; worker CPU process thật, lỗi nhập tác vụ được tiêm, 8.192 lượt. Bố trí 2×2 giữ thay đổi chính sách và detector tách biệt. So sánh chính critical-on/critical-off giữ nguyên thứ tự và retry, nhưng chỉ critical-on có luồng đo và sử dụng phản hồi. Simple-on dùng cùng thông tin với quyết định đơn giản hơn; không chọn lại đối chứng theo kết quả. Không có dò máy ngoài hoặc mã workload bên thứ ba.

Endpoint là trung bình log tỷ số P95 **theo DAG**, chuyển về % lợi ích; không dùng P95 gộp để kết luận thay thế. Một DAG chỉ có tám lượt lỗi nên P95 riêng là max; kế hoạch lực xấp xỉ dựa trên pilot, khoảng quan sát quyết định phân loại. Bootstrap phân tầng họ, 10.000 lần, cùng cụm ở mọi nhánh. Chênh lệch so cùng tín hiệu là phân tích phụ.

| Biến chính, critical-on so critical-off | Điểm (%) | Khoảng hai phía 95% (%) | Cận trên một phía 95% (%) |
|---|---:|---:|---:|
| Lợi ích P95 lỗi | +0.32 | [-4.86, +5.25] | +4.49 |
| Mức tăng P95 không lỗi | -0.03 | [-6.14, +7.88] | +6.77 |
| Mức tăng CPU toàn bộ | +12.52 | [+10.76, +14.44] | +14.10 |

| Nhánh | P95 lỗi gộp (ms) | P95 không lỗi gộp (ms) | CPU tổng (s) | Probe |
|---|---:|---:|---:|---:|
| simple-off | 85.28 | 61.54 | 103.876 | 0 |
| simple-on | 87.87 | 61.65 | 117.014 | 68370 |
| critical-off | 84.21 | 61.88 | 104.793 | 0 |
| critical-on | 85.36 | 61.87 | 117.917 | 68769 |

Bảng JSON giữ cả tương phản với simple-on, kết quả theo từng họ/nhóm và các snapshot nhầm/bỏ sót +8/+20 ms; ca kết thúc trước mốc được giữ riêng. Dấu hiệu từ chối trên cổng giả lập là có nghĩa trực tiếp khi còn mới, không đo được sai tích cực ngoài thực tế; không đại diện cho mạng, crash, lỗi thầm lặng hay tải thật. Không có mở J90/J120 hoặc thay tiêu chí merge. Kết quả loại trừ, nếu đạt, là giới hạn hẹp của P95 theo nhóm, **không** chứng minh detector vô ích.

## Tái lập
```sh
python -m research.signal_confirm /tmp/AS-CONFIRM-01.jsonl
python -m research.signal_confirm_analysis /tmp/AS-CONFIRM-01.jsonl
python scripts/build_bundle.py
python -m unittest discover -s tests -q
```
Phân tích raw đã lưu: nối các mảnh theo thứ tự tên sau giải nén. Manifest SHA-256 bao phủ đủ 8.192 vết; số đo thời gian khi chạy lại có thể dao động. Không coi đây là đã nộp bài hoặc đã đạt nghiệm thu hệ thống.
