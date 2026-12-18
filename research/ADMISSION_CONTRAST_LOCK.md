# AS-SIGNAL-02 — cổng giữ nguyên, pilot mới

[A: nghiệm thu merge; B: sẵn sàng bản thảo](APPLIED_SCIENCES_PROTOCOL.md) giữ nguyên.
12 nhóm phát triển mới, seed 20261219, hai lần lặp, 40 tác vụ/DAG, hai worker cục bộ. Bốn trạng thái: khỏe, vòng điều khiển chậm 10 ms mà vẫn nhận việc, và từng worker từ chối việc từ mốc lỗi. Jitter vòng phát 0–0,8 ms, thay đổi theo nhóm. Không mở J90/J120. Lấy P95 gần nhất theo từng nhánh, nhóm ca lỗi và ca không lỗi; 2.000 bootstrap ghép cặp theo DAG. So khớp bố trí, thứ tự chính sách được xáo có seed, ghi mọi dòng. 

Bốn nhánh: terminal-detector-off; terminal-detector-on để tách chi phí detector; simple-union (né khi heartbeat cũ hoặc trả lời từ chối); explicit (chỉ né khi từ chối còn mới). Hai nhánh sau đọc cùng giao thức tín hiệu. Probe chỉ gọi cổng kiểm tra nhận việc cục bộ, đúng cổng worker dùng, không đọc nhãn tình huống ở controller. Tín hiệu im lặng là không biết; chỉ worker terminal mới đóng miền. Hệ thống không gửi probe ra ngoài hoặc chạy payload. Hai ca lỗi là lời từ chối mô phỏng chứ không phải crash. Chi phí gồm probe, luồng detector và điều phối từ lúc worker sẵn sàng; đo duty chung ngoài số tích lũy mỗi probe. 

Đo ma trận tại onset+8 ms và thời điểm nghi ngờ/xác nhận đầu theo từng lane. Cổng development: explicit cần giảm 5% P95 lỗi so với terminal-off, terminal-on và simple-union, với CPU/P95 không lỗi không tăng quá 3% so từng nhánh. Không thay điều kiện A/B. Không chọn tham số sau xem kết quả rồi đem lại cùng dữ liệu xác nhận.
