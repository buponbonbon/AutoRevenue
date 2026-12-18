# AS-PAYOFF-v1 · Tín hiệu lỗi có đáng dùng khi nào?

[Đề cương đã khóa](SIGNAL_PAYOFF_V1_LOCK.md) · [Tiêu chí merge và bản thảo](APPLIED_SCIENCES_PROTOCOL.md) · [Dữ liệu và phân tích](results/signal_payoff/).

Phiên này kiểm tra quy tắc dự báo bằng đặc trưng DAG biết trước, không phải một lần tinh chỉnh sau xem kết quả. Dùng nhãn lợi ích độc lập: ở mỗi nhóm đều thực thi forced và off, không dùng kết quả nhánh gated để tự chấm dự báo. Tín hiệu được đo ở process worker thật; trường hợp lỗi nhập tác vụ được tiêm cục bộ. Không dò máy ngoài, không dùng mốc lỗi hay trạng thái thí nghiệm làm đặc trưng. Nhánh sham có cả cơ chế gửi probe nhưng bỏ qua phản hồi trong định tuyến. Giữ nguyên digest và trần của lớp thử. Mã khóa trước rồi mới đo; PR #8 làm dữ liệu quá khứ, không mở J90/J120.

Khả năng phân biệt do cấu trúc tổng hợp hẹp/rộng chỉ là pilot. Nhãn lợi ích theo nhóm dùng 10 lượt lỗi, nên P95 nearest-rank theo nhóm là max và nhãn có thể nhạy với nhiễu thời gian. Bootstrap ghép theo nhóm với 2.000 lần là mô tả; không phải khoảng xác nhận prelock hai bộ chưa xem. Giữa các nhánh, việc có hoàn tất trước mốc chẩn đoán là nội sinh; raw giữ riêng chưa quan sát/đã kết thúc, không coi đó là âm tính. CPU tính từ gần ready và bao gồm luồng kiểm tra; không diễn giải mức chênh CPU như riêng chi phí một probe. Tiến trình giả lập tái hiện từ chối nhập việc, không phải worker crash hay mất mạng.

## Tái lập
```sh
python -m research.signal_payoff /tmp/AS-PAYOFF-v1.jsonl
python -m research.signal_payoff_analysis /tmp/AS-PAYOFF-v1.jsonl
python scripts/build_bundle.py
python -m unittest discover -s tests -q
```
Expect 960 hàng (mỗi hàng xác minh 40 tác vụ); wall time không cần trùng byte. Dữ liệu gzip và bảng JSON đủ truy ra số đo theo phần cứng/lần chạy; không đưa vào kết quả P95 của audit tick 18/18/15. [Chen–Toueg–Aguilera](https://doi.org/10.1109/TC.2002.1004595) đã nghiên cứu chất lượng detector; điểm nghiên cứu cần chứng minh ở đây là dự báo điều kiện **tín hiệu đáng chi phí**, không phải heartbeat mới.

## Số liệu pilot v1

| Nhánh | P95 lỗi mọi nhóm (ms) | P95 không lỗi mọi nhóm (ms) | CPU mọi nhóm (s) | Số probe | P95 lỗi nhóm dự báo đáng (ms) |
|---|---:|---:|---:|---:|---:|
| off | 82.72 | 68.77 | 14.363 | 0 | 80.87 |
| forced | 93.38 | 72.56 | 16.250 | 16901 | 69.07 |
| gated | 90.97 | 76.09 | 16.649 | 1067 | 80.57 |
| sham | 86.80 | 65.96 | 16.077 | 941 | 75.13 |

Nhãn lợi ích độc lập forced vs off:
- yes: 0/6 nhóm.
- no: 0/6 nhóm.
- uncertain: 0/0 nhóm.
- Chênh lệch tỷ lệ: +0.00 điểm phần trăm. Coverage 100.0%.

**Cổng pilot: không đạt. Giữ J90/J120 niêm phong, không tinh chỉnh lại trên cùng dữ liệu.**

Dù kết luận pilot thế nào, chưa đạt nghiệm thu merge/bản thảo, chưa chứng minh novelty hoặc sức hút 8/10.
