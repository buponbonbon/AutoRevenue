# Lập lịch song song khi nhiều tác vụ phụ thuộc cùng một năng lực

## Mục tiêu chính: The Journal of Supercomputing

Cập nhật 17/12/2026. [Phạm vi tạp chí](https://link.springer.com/journal/11227/aims-and-scope)
phù hợp với hướng thuật toán và đánh giá hiệu năng của DAG song song. JAAMAS
là mục tiêu cũ ở P0. Nghiên cứu chưa sẵn sàng nộp bài.

**Chưa chạm trần.** Việc ghi nhớ và chia sẻ lỗi đơn thuần trùng với cơ chế
circuit breaker. Hướng mới là xác định tập lớn nhất các tác vụ có thể chờ
phản hồi mà không làm tăng thời gian hoàn tất so với xử lý lỗi ngay, khi giữ
thứ tự worker, thời điểm báo đầu tiên và giả định tối đa một miền lỗi kéo dài.

- [Định lý, phản ví dụ và lệnh tái lập](INCIDENT_ENVELOPES.md)
- [So sánh với công trình liên quan](NOVELTY.md)
- [Giao thức đã khóa](REPLAY_PROTOCOL.md) và [kết quả từng họ](results/incident-v1/families.csv)

Trên 12 họ workflow độc lập với tập phát triển, chỉ cấu trúc DAG và thời lượng
đến từ bản ghi thật. Miền lỗi và sự cố được mô phỏng. Mức giảm trung bình là
**24,44% công chạy lỗi, tương đương 1,01% tổng công**. Khi gộp toàn bộ thời
lượng thay vì cho mỗi họ trọng số bằng nhau, mức giảm tổng công chỉ còn 0,30%.
Với ngân sách cố định, tỷ lệ tác vụ xác minh tăng từ 82,96% lên 84,17% nhưng
có 23 lượt kém hơn. Quy tắc chỉ dùng độ trễ cho phép lúc hệ khỏe hòa trên tập
chính. Lợi thế của thuật toán đầy đủ hiện nằm ở bảo đảm và phản ví dụ.

## P0: bối cảnh và mục tiêu trước đây

Bảng dưới đây lưu lựa chọn ngày 02/12/2026, không phải thứ tự ưu tiên hiện tại.

| Mức ưu tiên | Tạp chí | SCImago 2025 | Điều kiện chọn |
|---|---|---|---|
| Mục tiêu cũ ở P0 | *Autonomous Agents and Multi-Agent Systems* (JAAMAS, Springer) | **Artificial Intelligence Q2**, SJR 0.716 | Trình bày đóng góp vào quyết định và điều phối của tác tử. Cần đánh giá trên workflow có công cụ và phân tích khi tín hiệu blocker thất bại. |
| Dự phòng | *ACM Transactions on Autonomous and Adaptive Systems* (TAAS) | **Software Q2**, **Control and Systems Engineering Q2**, **Computer Science (miscellaneous) Q2**, SJR 0.719 | Chọn nếu câu chuyện mạnh nhất là cơ chế thích ứng và thiết kế hệ thống. Kiểm tra ACM Open hoặc phí/miễn phí ở đơn vị tác giả trước khi nộp. |
| Dự phòng nếu nghiêng về lập lịch | *Journal of Scheduling* | **Artificial Intelligence Q2**, **Management Science and Operations Research Q2**, best quartile **Q1**, SJR 0.671 | Cần mô hình stochastic scheduling rõ, oracle và đánh giá gap. Cần xác nhận đơn vị của tác giả chấp nhận Q2 theo ngành vì best quartile là Q1. |

Các con số được đối chiếu ngày 02/12/2026 từ bản sao dữ liệu SCImago đóng đinh theo commit bên dưới. Đây là quartile **SJR theo ngành và năm**, còn quartile **JCR** và phương án xuất bản với vốn 0 VND cần xác nhận trước khi nộp. Cổng nhà xuất bản bị chặn trong Cloud hiện tại nên điều khoản phí chưa được xác nhận. Hai ứng viên ghi chưa nhất quán trong báo cáo, *IEEE Transactions on Artificial Intelligence* và *Engineering Applications of Artificial Intelligence*, đều là Q1 ngành Artificial Intelligence theo cùng bản dữ liệu 2025. Mức ưu tiên ở đây là ưu tiên của dự án.

Nguồn xếp hạng và phạm vi [bản sao SCImago](https://github.com/ikashnitsky/sjrdata/blob/c3ed19f683b7385650d4f75e20202fd892297289/data-raw/sjr-journal/sjr_journals-2026.parquet), [cách lấy dữ liệu](https://github.com/ikashnitsky/sjrdata/blob/c3ed19f683b7385650d4f75e20202fd892297289/dev/sjr-get-data-download-read-yearly-backup.R), [JAAMAS trên SCImago](https://www.scimagojr.com/journalsearch.php?q=24157&tip=sid), [phạm vi JAAMAS](https://link.springer.com/journal/10458/aims-and-scope), [phạm vi TAAS](https://dl.acm.org/journal/taas), [chính sách xuất bản ACM](https://www.acm.org/publications/openaccess).

## Giả thuyết ban đầu của P0

**Khả thi dưới dạng giả thuyết có thể bác bỏ. Chưa đủ bằng chứng để khẳng định cơ chế mới.** DAG, giới hạn ngân sách, fallback và xác thực đầu ra là cấu phần quen thuộc. Công thức điểm greedy trong báo cáo phù hợp làm heuristic. Đóng góp cần kiểm tra là một tín hiệu lỗi **dùng chung theo năng lực** có thể thay đổi quyết định cho nhiều nút trong DAG và làm tăng đầu ra đã xác minh với chi phí cố định.

- **H1.** Với blocker dai dẳng và dùng chung, truyền quan sát giữa các task giảm số lần thử phí công và tăng tổng giá trị đầu ra đã xác minh so với greedy có fallback cục bộ. Cần đo riêng khi blocker độc lập, hiếm hoặc có tín hiệu sai. Trong trường hợp sau, truyền blocker có thể bỏ lỡ đường xử lý hợp lệ.
- **H2.** Điểm mở khóa tăng giá trị đầu ra trên DAG có bước chuẩn bị giá trị thấp. Đo mức suy giảm khi nhiều task con cạnh tranh cùng ngân sách. Pilot có sẵn phản ví dụ này.
- **Đảm bảo cần kiểm tra.** Chỉ mở khóa con sau khi bằng chứng của cha hợp lệ. Tính phí cả lần thử thất bại. Phân biệt hoàn thành, không còn hành động khả thi và dừng sớm khi vẫn còn hành động khả thi. Giá trị đã xác minh là tổng điểm dự kiến trước của các task đạt kiểm tra. Chi phí, số lượt can thiệp và lỗi bằng chứng được phân tích riêng.

Đối chứng gần nhất cần đọc toàn văn thuộc ba nhóm: online/stochastic resource-constrained project scheduling có tài nguyên gián đoạn, workflow engine có theo dõi outage/circuit breaker để chọn tuyến thay thế, và tác tử bị giới hạn ngân sách có supervisor kiểm chứng. So sánh theo loại quan sát, mức lan truyền, phụ thuộc, chi phí thử và điều kiện hoàn thành. Nếu có cơ chế tương đương về mặt quyết định, chỉ tiếp tục bài khi benchmark và thực nghiệm chỉ ra phát hiện có giá trị độc lập. Các trích dẫn INTENT, Bounded Autonomy, PCP, QGP và ECT trong báo cáo đính kèm cần truy lại đúng tác giả, phiên bản và DOI/arXiv trước khi dùng. Câu “chưa có công trình nào kết hợp toàn bộ” vẫn là giả thuyết tìm kiếm.

Các mốc đối chiếu đã xác định gồm [TheAgentCompany](https://github.com/TheAgentCompany/TheAgentCompany), [Remote Labor Index](https://github.com/centerforaisafety/rli_evaluation_platform), [Vending-Bench](https://arxiv.org/abs/2502.15840) và [Apache Airflow](https://github.com/apache/airflow). Số liệu leaderboard phụ thuộc phiên bản và nằm ngoài phạm vi của pilot.

## P0 đã chạy được

Từ gốc repository với Python 3.10 trở lên, pilot chạy offline bằng thư viện chuẩn.

```sh
python -m research.pilot --summary
python -m research.pilot > /tmp/autorevenue-development-pilot.json
python -m unittest discover -s tests -p 'test_research_scheduler.py' -v
```

Scheduler chạy tuần tự trên DAG. Mỗi task có các tuyến được khai báo trước. Mỗi lần thử trừ chi phí đã biết trên ba trục `(effort, spend, human)` và giữ ngân sách không âm bằng điều kiện kiểm tra trước khi chạy. Chi phí cố định là giả định của mô phỏng. Tuyến đã thử được loại để tránh lặp vô hạn. Mọi chính sách đều có fallback, kiểm tra artifact theo fixture và cùng quy tắc dừng. Chính sách chia sẻ blocker chỉ biết điểm nghẽn sau khi tuyến trả lỗi, sau đó loại các tuyến dùng chung năng lực bị chặn trong instance. Nó không xét blocker tạm thời ở P0. Điểm mặc định là `value / effort`. Biến thể mở khóa cộng nửa giá trị của mỗi con sẽ sẵn sàng trực tiếp và đủ ngân sách nếu xét riêng.

| Kịch bản phát triển | Greedy cục bộ | Chỉ chia sẻ blocker | Chỉ điểm mở khóa | Kết hợp |
|---|---:|---:|---:|---:|
| Outage dùng chung | 5 | 9 | 5 | 9 |
| Năng lực hoạt động | 12 | 12 | 12 | 12 |
| Chuỗi phụ thuộc | 2 | 2 | 8 | 8 |
| Bằng chứng sai | 2 | 2 | 2 | 2 |
| Phản ví dụ điểm mở khóa | 4 | 4 | 3 | 3 |
| Hỗn hợp, ngân sách hẹp | 7 | 12 | 7 | 12 |
| Hỗn hợp, ngân sách rộng | 12 | 16 | 19 | 19 |

Số trong bảng là điểm đầu ra đã xác minh. Đây là bảy fixture được thiết kế để thử cơ chế. Chúng dùng artifact tổng hợp với kiểm tra khớp chuỗi, ngân sách theo đơn vị mô phỏng, không gọi LLM và không đo doanh thu. Bảng chưa hỗ trợ suy luận thống kê hay kết luận về hiệu quả trên benchmark độc lập.

## Lộ trình P0 ban đầu (lưu để đối chiếu)

| Giai đoạn | Công việc | Tiêu chí qua giai đoạn |
|---|---|---|
| **P0 · Hoàn thành trong PR** | Giữ lịch sử Turn, chọn JAAMAS, mô hình hóa DAG/chi phí/tuyến, viết pilot, đối chứng recovery cục bộ và ablation. | Kiểm thử chặn vượt từng trục ngân sách, tính phí lần thử lỗi, bằng chứng sai không mở khóa con. Pilot phải tái tạo được cả cải thiện và phản ví dụ. |
| **P1 · Tuần 1–2** | Tìm prior art và lập bảng gần nhất. Mở rộng sang blocker tạm thời, tín hiệu sai, tuyến thay thế hợp lệ và chi phí chặn theo giới hạn trên. Xây oracle DP trên instance nhỏ với cùng thông tin quan sát, có thể báo riêng upper bound biết trước. | Chốt định nghĩa mô hình và điểm khác biệt với prior art. Freeze metric sơ cấp là giá trị đã xác minh tại ngân sách định trước. |
| **P2 · Tuần 3–5** | Tạo 10–20 họ workflow một cách độc lập từ kịch bản thực tế và giữ riêng các họ phát triển/đánh giá. Thêm baseline FIFO hoặc critical-path có cùng fallback, policy chia sẻ blocker có thời hạn, và ablation. Mỗi policy chạy trên cùng instance và seed. | Freeze phiên bản và effect size có ý nghĩa trước khi mở tập đánh giá. Chọn số lần chạy theo biến thiên pilot và chi phí, không coi nhiều lần chạy cùng DAG là nhiều họ độc lập. |
| **P3 · Tuần 6–8** | Đo chênh lệch cặp với khoảng tin cậy theo họ workflow, gap so với oracle, chi phí, blocker lặp, đầu ra không hợp lệ và can thiệp. Đánh giá theo mật độ DAG, độ tương quan blocker, chất lượng tín hiệu và ngân sách. Kiểm tra chuyển giao trên workflow dùng công cụ trong sandbox với verifier riêng. | Giữ claim nếu lợi ích xuất hiện trên tập giữ riêng trước baseline mạnh, vượt effect size đã chọn và không đánh đổi tính hợp lệ. Công bố cả trường hợp bất lợi. Nếu đạt lợi ích chỉ ở fixture thiết kế, thu hẹp hoặc đổi claim trước khi viết bài. |
| **P4 · Tuần 9–10, có điều kiện** | Viết bản thảo theo tạp chí mục tiêu hiện hành. Đóng băng artifact tái tạo, giấy phép, tài liệu tham chiếu, giới hạn, kiểm tra JCR nếu đơn vị yêu cầu và phương án xuất bản. | Nộp sau khi xác minh scope/quartile/phí và qua P3. |

Mục tiêu phát triển là kiểm tra bài toán điều phối. Kịch bản thử nghiệm có thể lấy cảm hứng từ hạn mức, quyền và lỗi môi trường trong lịch sử. Hồ sơ khách hàng, credential, giao dịch và lead của nhánh kinh doanh nằm ngoài artifact nghiên cứu.

## Follow-up: worker placement (2026-12-17)

[Recovery-aware worker placement](WORKER_PLACEMENT.md) changes which slot
runs each task rather than extending waits in a fixed worker order. The
locked 1,200-run comparison did not establish a global P95 win; exact
pruning lowers solver CPU while preserving all selected placements.

## Fail-stop local continuation study

[Mechanism, proof, locked protocols, and held-out results](FAIL_STOP_CONTINUATION.md).
The follow-on study isolates a tight failed-work booking charge and preserves
the negative latency comparison as well as the independent CPU replication.

## Verification-frontier acceptance lab

[Acceptance run design](WITNESS_ACCEPTANCE_PROTOCOL.md) ·
[Development results and methods](WITNESS_FRONTIER.md). This isolated
offline lab preserves the no-go evidence; it did not consume the two
reserved holdout panels.
