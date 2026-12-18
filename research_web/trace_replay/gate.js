"use strict";
function gate(mode) {
  if (mode !== "measured") return ["Chưa đủ bằng chứng để quyết định", "192 trace: đa nguồn sai 3 ca, đối chứng mạnh nhất sai 5 ca. Không có số đo P95 hay CPU khi chuyển việc; kết quả proxy không qua ngưỡng cộng thêm 5 điểm phần trăm."];
  const benefitPoint = 0.32, benefitUpper = 4.49, cpuUpper = 14.10, healthyUpper = 6.77;
  return [
    benefitUpper < 5 || cpuUpper > 3 || healthyUpper > 3 ? "Không khuyến nghị bật trong bố trí đã thử" : "Chưa đủ bằng chứng để quyết định",
    "128 DAG, 8.192 lượt, worker CPU thật với lỗi tiêm. Cùng chính sách đường găng: bật so với tắt detector. Lợi ích P95 theo DAG: +" + benefitPoint.toFixed(2) + "%; cận trên một phía 95% +" + benefitUpper.toFixed(2) + "% < 5%. CPU tổng tăng 12,52%; cận trên +" + cpuUpper.toFixed(2) + "% và cận trên P95 khỏe +" + healthyUpper.toFixed(2) + "%, vượt trần +3%."
  ];
}
if (typeof module !== "undefined") module.exports = gate;
if (typeof document !== "undefined") {
  const source = document.getElementById("gate-source"), result = document.getElementById("gate-result");
  const render = () => { const [verdict, details] = gate(source.value);
    const h = document.createElement("h3"), p = document.createElement("p");
    h.textContent = verdict; p.textContent = details; result.replaceChildren(h, p); };
  source.addEventListener("change", render); render();
}
