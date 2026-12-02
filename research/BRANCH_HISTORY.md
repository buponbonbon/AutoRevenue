# Lịch sử thực thi AutoRevenue

Đối chiếu theo thứ tự commit từ `origin/main` (`4574981`) đến Turn 25 (`d19f742`). Có **24 nhánh Turn trên GitHub** và **31 commit** sau commit gốc. Turn 11 có commit `bdb5cff` nằm trong lịch sử Turn 12. Mọi đầu nhánh đều là tổ tiên của Turn 25. PR giữ chuỗi commit đó, vì vậy khi hợp nhất hãy dùng **Create a merge commit** để các SHA và liên kết tiếp tục truy được từ `main` sau khi xóa nhánh. Đường dẫn dưới đây trỏ đến cây tệp của PR.

| Phiên bản và SHA | Kết quả trong phiên bản | Tệp hoặc dấu vết chính |
|---|---|---|
| Main `4574981` | Khởi tạo repository với README và cấu hình Git. | [README](../README.md) |
| Turn 01 `06c0c42` | Quy tắc vận hành, sổ tài chính, SafeSeed CLI/web và thí nghiệm nhu cầu. | [SafeSeed](../src/safeseed/core.py), [EXP-001](../experiments/EXP-001.md) |
| Turn 02 `5a40514` | Rà soát thương mại, siết xử lý đầu vào SafeSeed, thêm xử lý ảnh hàng loạt. | [Audit](../docs/TECHNICAL_AUDIT_SAFESEED.md), [image batch](../src/studios/image_batch.py) |
| Turn 03 `10b30bd` | Hunter, evaluator và capability router. Thêm SVG Studio cùng test. | [Engine](../src/engine), [test](../tests/test_engine_and_studios.py) |
| Turn 04 `9568c46` | Thu thập 30 cơ hội, evaluator năm trạng thái, danh mục dịch vụ. | [Snapshot](../data/opportunities_turn04_archive.json), [catalog](../portfolio/SERVICE_CATALOG.md) |
| Turn 05 `c30a7eb` | Cách ly cơ hội đáng ngờ và yêu cầu xác minh nguồn tiền độc lập trước khi sẵn sàng thực thi. | [Audit](../docs/SECURITY_AUDIT_TURN05.md), [test](../tests/test_turn05_security.py) |
| Turn 06 `161df39` | Bộ ba mẫu web, schema dữ liệu mới và CI/test đóng gói. | [Templates](../products/web_templates_v1/templates), [CI](../.github/workflows/ci.yml) |
| Turn 07 `c254dbb` | Script build ZIP, artifact CI, sửa template và làm rõ giấy phép. | [Build](../scripts/build_bundle.py), [license](../products/web_templates_v1/LICENSE.txt) |
| Turn 08 `eee4027` | Site Factory từ JSON, khảo sát đối thủ và chi phí PayPal. | [Site Factory](../products/web_templates_v1/build_site.py), [khảo sát](../docs/COMPETITIVE_ANALYSIS_TEMPLATES.md) |
| Turn 09 `6c37d8b` | Xác thực cấu hình, escape HTML và xem thử trên trình duyệt (`9fc1faa`). Chuẩn bị onboarding Fiverr/Upwork. | [Test](../tests/test_turn09_site_factory.py), [onboarding](../onboarding/FREELANCE_ONBOARDING.md) |
| Turn 10 `3eb4317` | Chuyển trọng tâm sang freelance, ghi nhận 10 việc Freelancer.com và soạn 3 đề xuất. | [Leads](../data/freelance_turn10_jobs.md) |
| Turn 11 `bdb5cff` | Sửa evaluator để scraping hợp lệ không bị loại theo từ khóa, điều chỉnh đánh giá giới hạn Freelancer. | [Test](../tests/test_turn11_universal.py) |
| Turn 12 `12b9b9e` | Chính sách crypto Việt Nam, phân biệt thưởng crypto với tiền VND về ngân hàng. | [Compliance](../docs/PLATFORM_COMPLIANCE.md), [ledger](../docs/FINANCIAL_LEDGER.md) |
| Turn 13 `992557f` | Đánh giá cash-flow dropshipping, POD và affiliate ACCESSTRADE. | [Audit](../docs/DROPSHIPPING_AND_POD_AUDIT.md) |
| Turn 14 `23de420` | Protocol V2 phân loại blocker, 5 việc Upwork, 3 đề xuất và mẫu POD đầu tiên. | [Protocol](../docs/OPERATING_PROTOCOL_V2.md), [Upwork](../data/upwork_turn14_jobs.md) |
| Turn 15 `4e3484f` | Đánh dấu chi phí trả trước ở Upwork/Freelancer, khảo sát kênh vốn 0 và thêm mẫu POD. | [Compliance](../docs/PLATFORM_COMPLIANCE.md) |
| Turn 16 `f9da4c1` | Đóng gói hồ sơ Contra, hai dịch vụ và demo trích xuất/RAG. | [Onboarding](../onboarding/CONTRA_ONBOARDING.md), [demo](../portfolio/demos) |
| Turn 17 `e06c73e` | Rà soát Contra, demo HTML parser/TF-IDF (`7b9aa15`), tiến độ hồ sơ (`23a0a74`, `2802070`), chuyển từ daemon theo giờ (`7fd4212`) sang SQLite dedup theo sự kiện. | [Poller](../scripts/event_poller.py), [automation](../docs/BACKGROUND_AUTOMATION.md) |
| Turn 18 `8531287` | Kiểm tra dịch vụ Contra, sửa đường chạy poller và bắt đầu log First Dollar. | [Log](../experiments/7DAY_FIRST_DOLLAR_CHALLENGE.md) |
| Turn 19 `3999324` | Ghi nhận 5 việc PeoplePerHour, gặp kiểm tra Cloudflare ở Payhip, chuẩn bị ảnh Contra. | [Leads](../data/peopleperhour_turn19_jobs.md) |
| Turn 20 `150c98f` | Repo ghi nhận đăng sản phẩm giao tự động trên Contra và rà thêm 5 lead PeoplePerHour. | [Leads](../data/peopleperhour_turn20_leads.md), [log](../experiments/7DAY_FIRST_DOLLAR_CHALLENGE.md) |
| Turn 21 `29aae28` | Protocol V2.1 chuyển trọng tâm sang khách hàng, kiểm tra URL Contra, chuẩn bị 4 lead PeoplePerHour và 1 lead HN. | [Pipeline](../data/pipeline_turn21.md), [protocol](../docs/OPERATING_PROTOCOL_V2.md) |
| Turn 22 `b8c0dc7` | Kiểm tra đơn đăng ký/credit (`2b2e66d`) rồi ghi nhận phí £11.95/tháng ở bước nộp đơn. | [Compliance](../docs/PLATFORM_COMPLIANCE.md), [log](../experiments/7DAY_FIRST_DOLLAR_CHALLENGE.md) |
| Turn 23 `9523e9f` | Rà Contra/HN, ghi một cơ hội cần phê duyệt. | [Log](../experiments/7DAY_FIRST_DOLLAR_CHALLENGE.md) |
| Turn 24 `9694154` | Website bán hàng tĩnh VI/EN, demo CSV và cấu hình Wrangler. | [Website](../agency_site/public/index.html), [Wrangler](../agency_site/wrangler.jsonc) |
| Turn 25 `d19f742` | Repo ghi nhận Wrangler chạy được và còn thiếu OAuth cho triển khai. Kết sprint với 0 đơn, 0 VND doanh thu và lợi nhuận. | [Execution Status](../docs/EXECUTION_STATUS.md) |

## Chuyển thành câu hỏi thực nghiệm

Protocol V2.1 ghi lại phân loại blocker và quy tắc chuyển sang kênh khả thi. Evaluator cung cấp ví dụ về cổng chi phí, xác minh và phân quyền. Poller có dedup theo khóa sự kiện trong SQLite và báo nguồn chưa kết nối khi chạy trực tiếp. Lịch sử này gợi ra tình huống **một giới hạn tài nguyên hoặc quyền làm kẹt nhiều bước dùng chung năng lực**. Dữ liệu khách hàng, đường dẫn cơ hội, trạng thái payout và kết quả doanh thu lịch sử nằm ngoài tập đo của bài. Các trạng thái nền tảng trong bảng phản ánh ghi nhận trong repo tại từng Turn.
