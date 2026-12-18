# AS-REPLAY-01 · Phát lại quyết định với ba nguồn bằng chứng

[Đề cương khóa trước](MULTISOURCE_REPLAY_LOCK.md) · [Dữ liệu & phân tích](results/multisource_replay/) · [Web tĩnh](../research_web/trace_replay/README.md).

## Kết quả
Thu đủ 288 trace tổng hợp bằng process CPU cục bộ; 192 trace evaluation thuộc 24 nhóm riêng, 96 trace development giữ làm bối cảnh, không dùng tinh chỉnh giữa vòng. Tại 20 ms:

| Quy tắc | Lỗi/192 | Báo nhầm | Bỏ sót |
|---|---:|---:|---:|
| Chỉ log + DAG | 43 | 43 | 0 |
| Chỉ tiến độ + DAG | 5 | 5 | 0 |
| OR đơn giản cùng tín hiệu + DAG | 45 | 45 | 0 |
| Ghép có đối chiếu | 3 | 3 | 0 |
| Ghép · bỏ log | 10 | 0 | 10 |
| Ghép · bỏ tiến độ | 13 | 13 | 0 |
| Ghép · bỏ DAG | 14 | 14 | 0 |

So với OR, sai số giảm 21,88 điểm phần trăm [−28,65; −15,63]. So với nguồn mạnh nhất là tiến độ + DAG, chỉ giảm 1,04 điểm phần trăm [−2,60; 0,00]. Các khoảng mô tả 95% ghép theo nhóm. **Không đạt cổng khóa ≥5 điểm phần trăm và khoảng dưới 0 so với từng đối chứng.** Mất nguồn trong cùng trace bộc lộ điểm yếu: mất log chuyển sang bỏ sót, mất chuỗi hoặc DAG tăng báo nhầm. Quan sát này hữu ích để minh họa chính sách; không chứng minh lợi ích triển khai.

## Diễn giải đúng phạm vi
Chuỗi tiến độ và log là hai quan sát khác nhau của cùng worker tổng hợp, không nhất thiết độc lập. Graph là bối cảnh và cũng góp phần định nghĩa nhãn proxy; lợi thế khi có DAG không phải chứng cứ độc lập và không được dùng như claim đo lỗi tốt hơn. Không có chuyển việc thật trong nghiên cứu; không kết luận giảm P95/CPU workflow. CPU thu trace trung vị 12,55 ms và P95 thời gian thu 35,32 ms chỉ mô tả phép tiêm lỗi cục bộ. Không mở J90/J120, không thay cổng merge/bản thảo. [Eadro](https://arxiv.org/abs/2302.05092) đã nêu cách kết hợp nhiều nguồn; prototype không tuyên bố novelty chỉ nhờ ghép dữ liệu.

## Gói web
Bốn điều khiển: chọn ca, kéo/phát timeline, ẩn từng nguồn, mở nhãn đối chiếu. Mọi khuyến nghị có mốc quan sát và lý do; cùng khung nhìn hiển thị các đối chứng. Mở trực tiếp index.html, không fetch, upload, backend, SDK ngoài hay điều khiển worker. Gói triển khai tĩnh ở thư mục riêng, không đụng SafeSeed. Hướng dẫn tạo lại có trong README; chạy phân tích trên raw đã lưu để tái lập đúng con số, hoặc thu lại để đo độ dao động máy.

Kiểm thử tự động: bộ đối chiếu Python/JS qua 3.968 tổ hợp ca, mốc, nguồn và quy tắc; Node chạy các tương tác chọn ca, đổi mốc, ẩn nguồn và chính sách không kết nối. Không xác nhận hiển thị bằng trình duyệt đồ họa trong lượt này: Chromium thiếu binary, quyền tải qua mạng không được cấp, và WebKit cục bộ thiếu display hoạt động. Gói HTML/CSS/JS đã sẵn để mở ngoại tuyến.
