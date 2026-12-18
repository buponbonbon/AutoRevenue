# AS-SIGNAL-01 — Phép thử heartbeat cục bộ

## Luận điểm bản thảo
*When Does Earlier Worker-Failure Evidence Improve Tail Latency?* là câu hỏi ứng dụng, không phải lời hứa scheduler mới nhanh hơn. AR-DIAG-01 cho P95 18/18/15 tick trong mô hình có biết trước; phép thử mới dùng wall time mili giây và process CPU đo thật trên hai process, lỗi từ chối nhập công việc được mô phỏng. Không dùng nhãn, onset hay delay làm đầu vào của quyết định. Heartbeat vắng có thể do lỗi hoặc stall; quyền giải phóng giữ chỗ chỉ đến từ báo cáo terminal. Việc hạn chế một tác vụ đang chạy/lane (≤2200 vòng), dừng nhận sau terminal fail, kiểm tra digest và không thử dư giữ giới hạn hỏng của mỗi miền trong mô hình này.

Heartbeat và đánh đổi độ trễ/sai cảnh báo không phải mới: [Chandra–Toueg](https://doi.org/10.1145/226643.226647), [Chen–Toueg–Aguilera](https://doi.org/10.1109/TC.2002.1004595). Khác biệt cần chứng minh là khi nào một tín hiệu nghi ngờ đáng dùng để định tuyến DAG dưới trần công việc hỏng, đối chiếu cả quy tắc tránh tạm đơn giản nhận cùng tín hiệu. Không thay thiết kế khi nhìn vào kết quả.

## Phương pháp, sai số và chi phí
Mỗi lượt kiểm tra digest của mọi đầu ra. Thời gian tường tính từ release đến xác minh cuối cùng. CPU đo tiến trình worker (gồm khởi động, luồng heartbeat và xử lý công việc) cộng CPU của vòng controller; do đó là chi phí toàn phiên worker mới, không tách riêng chi phí đường chạy dài hạn/chi phí CPU khởi động của controller. Chi phí ghi heartbeat riêng là tổng CPU quanh phép ghi, chỉ là cận dưới chi phí detector; cả ba nhánh đều bật detector. Không có đối chứng detector-tắt, nên không suy ra chi phí biên đầy đủ của detector. Mốc onset là thời điểm bộ tiêm lỗi lên lịch, không phải thời điểm nhận bằng chứng. Nhầm báo và bỏ sót đo tại một điểm 5 ms, không phải tỷ lệ trọn phiên. Lead dương khi nghi ngờ đến trước terminal cùng lane; báo cả cỡ mẫu vì đôi lúc terminal không xảy ra.

Hai lượt khởi động đầu tiên bị dừng do mốc lỗi vượt trước release. Giữ nguyên dòng đã hoàn tất, không trộn chúng vào phép phân tích chính. Sửa duy nhất phần đồng bộ mốc, khóa trước lần chạy chính. Cỡ mẫu được tính theo nhóm DAG chứ không coi 288 hàng là 288 DAG độc lập. Khoảng 95% ghép cặp 2.000 lần theo nhóm chỉ dùng chẩn đoán; không phải xác nhận chính thức. Khỏe gồm cả stall nhưng không có lỗi nhập việc. Mã lúc thử và dữ liệu gắn theo commit. Không release, không mở J90/J120, không nộp bài.

## Tái lập
```sh
python -m research.applied_signal /tmp/AS-SIGNAL-rerun.jsonl
python -m research.applied_signal_report /tmp/AS-SIGNAL-rerun.jsonl
python scripts/build_bundle.py
python -m unittest discover -s tests -q
```
Expected: đủ 288 hàng với 40 tác vụ kiểm chứng mỗi hàng; thời gian thật không cần trùng. Hai tệp partial là nhật ký chưa đủ cỡ mẫu. Bản lưu `development.jsonl.gz` chỉ cần giải nén để phân tích lại.

## Hạng mục còn thiếu để nộp
Một vòng xác nhận độc lập về hiệu quả của tín hiệu sớm với DAG mới, thiết kế và chi phí đã khóa, ít nhất thêm đối chứng detector-tắt để định lượng chi phí biên, chỉ số nhầm/bỏ sót theo nhiều mốc và ngưỡng có diễn giải ứng dụng. Cần Data Availability Statement trỏ tới bản dữ liệu/mã bất biến, và khai báo việc dùng GenAI nếu phù hợp với [hướng dẫn tác giả](https://www.mdpi.com/journal/applsci/instructions). Các tên tác giả, đóng góp, tài trợ và xung đột lợi ích cần được chính tác giả xác nhận; chưa tuyên bố sẵn sàng nộp.


## Kết quả phát triển (288 hàng)

[Dữ liệu và thống kê](results/applied_signal/)

| Nhánh | P95 lỗi (ms) | P95 không lỗi (ms) | CPU toàn phiên (s) | CPU ghi heartbeat (ms) | Nhầm/mẫu khỏe | Bỏ/mẫu lỗi | Báo sớm/có cả hai timestamp | Lead trung vị (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| terminal | 76.36 | 65.05 | 28.293 | 17.569 | 25/48 | 0/48 | 48/48 | 8.23 |
| simple | 67.02 | 76.79 | 26.590 | 17.324 | 24/48 | 0/48 | 46/46 | 7.56 |
| bounded | 76.50 | 63.52 | 27.277 | 20.900 | 24/48 | 0/48 | 48/48 | 7.76 |

**Không đạt cổng pilot.** Không kết luận quy tắc mới hơn baseline; dừng trước holdout.
Cổng merge và cổng bản thảo đều chưa đạt: chưa có đo xác nhận độc lập; kết quả chỉ áp dụng cho mẫu tổng hợp cục bộ.
Khoảng ghép cặp từng chỉ số so với từng đối chứng nằm trong summary.json.
