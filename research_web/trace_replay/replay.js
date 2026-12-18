"use strict";
function graphSlack(g) {
  const ef={},ls={};
  for(const n of g.nodes) ef[n.id]=n.ticks+Math.max(0,...g.edges.filter(e=>e[1]===n.id).map(e=>ef[e[0]]));
  const finish=Math.max(...Object.values(ef));
  for(const n of [...g.nodes].reverse()) {
    const next=g.edges.filter(e=>e[0]===n.id).map(e=>ls[e[1]]);
    ls[n.id]=(next.length?Math.min(...next):finish)-n.ticks;
  }
  return ls[g.target]-(ef[g.target]-g.nodes.find(n=>n.id===g.target).ticks);
}
function recommend(trace,cursor,mode,mask){
  let [l,s,g]=mask;
  if(mode==="log")s=false;
  if(mode==="series")l=false;
  const logs=l?trace.log:[];
  const reports=logs.filter(r=>r.ms>=cursor-12&&r.ms<=cursor&&r.kind==="wait");
  const series=s?trace.series.filter(r=>r.ms>=cursor-10&&r.ms<=cursor):[];
  const a=logs.some(r=>r.ms>=0&&r.ms<=cursor),b=series.length>=2;
  const stalled=b&&series[0].done===series.at(-1).done;
  const wait=reports.length>=2, tick=g?graphSlack(trace.graph):null;
  const alarm=mode==="fusion"?(a&&b?wait&&stalled:a?reports.length>=3:b?series.length>=4&&stalled:false):wait||stalled;
  const action=alarm&&(tick===null||tick<=4)?"reroute":!(a||b)?"unknown":"stay";
  return {action,alarm,slack:tick,log:reports.length,stalled,seen_log:a,series_n:series.length,
    refs:[...reports.map(r=>r.id),...(b?[series[0].id,series.at(-1).id]:[])]};
}
if(typeof module!=="undefined")module.exports={recommend,graphSlack};
if(typeof document!=="undefined"){
  const D=window.REPLAY_DATA;
  const e=q=>document.getElementById(q);
  const labels={normal:"Bình thường",slow:"Worker xử lý chậm",stall:"Chờ tài nguyên tạm",refusal:"Từ chối kéo dài"};
  const policies={log:"Chỉ log + DAG",series:"Chỉ tiến độ + DAG",simple:"Quy tắc OR + DAG",fusion:"Ghép có đối chiếu",
    no_log:"Ghép · bỏ log",no_series:"Ghép · bỏ tiến độ",no_dag:"Ghép · bỏ DAG"};
  const states={reroute:"Đề xuất chuyển lane",stay:"Chưa đề xuất chuyển lane",unknown:"Chưa đủ bằng chứng"};
  const svgns="http://www.w3.org/2000/svg";
  function tag(name,txt,cls){const n=document.createElement(name);if(txt!==undefined)n.textContent=txt;if(cls)n.className=cls;return n;}
  function svg(name,attrs,txt){const x=document.createElementNS(svgns,name);for(const [k,v] of Object.entries(attrs))x.setAttribute(k,v);if(txt)x.textContent=txt;return x;}
  for(const [i,r] of D.cases.entries()){const x=tag("option",labels[r.label]);x.value=String(i);e("case").append(x);}
  function setCell(id,text){e(id).textContent=text;}
  function gridRow(table,cols){
    const tr=tag("tr"); for(const [i,c] of cols.entries()){const cell=tag(i===0?"th":"td",String(c));if(i===0)cell.scope="row";tr.append(cell);}table.append(tr);
  }
  const f=n=>n.toLocaleString("vi-VN",{maximumFractionDigits:1});
  for(const [k,v] of Object.entries(D.summary.metrics))gridRow(e("measure"),[policies[k],f(v.error_pct)+"% · "+v.wrong,v.false_positive,v.false_negative]);
  setCell("study",D.summary.n_eval+" trace evaluation / "+D.summary.n_groups+" nhóm · mốc "+D.limit_ms+" ms. "+
    (D.summary.gate?"Đạt cổng proxy đã khóa; chưa phải bằng chứng hiệu năng production.":"Chưa đạt cổng proxy đã khóa; không suy ra tăng novelty hiệu năng."));
  function chart(visible,t){
    const x=svg("svg",{viewBox:"0 0 300 132",role:"img","aria-label":"Tiến độ theo thời gian, chỉ đến mốc đang xem"});
    const mapx=m=>22+9*m,max=Math.max(1,...visible.map(v=>v.done)),mapy=k=>103-76*k/max;
    x.append(svg("line",{x1:22,y1:103,x2:292,y2:103,class:"axis"}),svg("line",{x1:22,y1:20,x2:22,y2:103,class:"axis"}),
      svg("line",{x1:mapx(t),x2:mapx(t),y1:16,y2:103,class:"cursorline"}));
    if(visible.length)x.append(svg("polyline",{points:visible.map(v=>mapx(v.ms)+","+mapy(v.done)).join(" "),class:"progress"}));
    x.append(svg("text",{x:20,y:123,class:"charttxt"},"0"),svg("text",{x:256,y:123,class:"charttxt"},"30 ms"));
    return x;
  }
  function render(){
    const r=D.cases[Number(e("case").value)], t=Number(e("cursor").value);
    const mask=["logsrc","sersrc","dagsrc"].map(id=>e(id).checked);
    const picked=recommend(r,t,"fusion",mask);
    setCell("clock",t+" ms");
    const visibleLog=r.log.filter(x=>x.ms<=t);
    e("logs").replaceChildren();
    if(!mask[0]||!visibleLog.length)e("logs").append(tag("li",mask[0]?"Chưa có log tại mốc này.":"Log đang được ẩn.","muted"));
    else for(const v of visibleLog){
      const li=tag("li"), btn=tag("button",f(v.ms)+" ms","event");
      btn.type="button";btn.setAttribute("aria-label","Tới log "+v.id+" lúc "+f(v.ms)+" mili giây");
      btn.addEventListener("click",()=>{stop();e("cursor").value=String(Math.ceil(v.ms));render();e("cursor").focus();});
      li.append(btn,document.createTextNode(v.message+(picked.refs.includes(v.id)?" · bằng chứng "+v.id:"")));e("logs").append(li);
    }
    const vis=r.series.filter(s=>s.ms<=t);
    e("chart").replaceChildren(mask[1]?chart(vis,t):tag("p","Chuỗi tiến độ đang được ẩn.", "muted"));
    setCell("samples",mask[1]?(vis.length?vis.length+" mẫu · hoàn tất "+vis.at(-1).done+" mốc":"Chưa có mẫu."):"");
    e("dag").replaceChildren();
    if(mask[2]){
      const box=tag("div",undefined,"dagbox");
      for(const v of r.graph.nodes)box.append(tag("div",v.name+" · "+v.ticks+" tick",
        "node "+(v.id===r.graph.target?"target":(["ingest","join"].includes(v.id)?"full":""))));
      e("dag").append(box,tag("span","Nhận việc → Worker A / Nhánh song song → Xác minh","edge"));
    }else e("dag").append(tag("p","Đã ẩn DAG. Đây là ablation, không áp dụng giả định khẩn cấp trong triển khai.","muted"));
    setCell("slack",picked.slack===null?"Không có ngữ cảnh slack.":"Slack mục tiêu: "+picked.slack+" tick danh nghĩa.");
    e("decision").replaceChildren(tag("span",states[picked.action],"state"+(picked.action!=="stay"?" warnstate":"")));
    const reasons=[
      picked.seen_log?picked.log+" cảnh báo trong cửa sổ 12 ms.":"Không có log khả dụng.",
      picked.series_n>=2?(picked.stalled?"Không thấy tiến độ tăng trong cửa sổ 10 ms.":"Tiến độ vẫn tăng trong cửa sổ 10 ms."):"Không đủ mẫu chuỗi để kết luận.",
      picked.slack===null?"Ablation giả định tác vụ cần xử lý ngay.":picked.slack>4?"Slack >4 tick: chưa đáng điều chuyển trong proxy.":"Slack ≤4 tick: tác vụ nhạy trễ.",
      picked.refs.length?"Mốc dùng để quyết định: "+picked.refs.join(", ")+".":"Chưa có mốc đủ để truy ngược."
    ];e("reasons").replaceChildren(...reasons.map(v=>tag("li",v)));
    e("comparators").replaceChildren();
    for(const a of ["log","series","simple","fusion"])gridRow(e("comparators"),[policies[a],states[recommend(r,t,a,mask).action]]);
    setCell("truth",labels[r.label]+". Nhãn này không đi vào recommend().");
  }
  let timer=null;
  function stop(){if(timer!==null){clearInterval(timer);timer=null;}e("play").textContent="Phát";}
  e("play").addEventListener("click",()=>{
    if(timer!==null){stop();return;}
    if(Number(e("cursor").value)>=30)e("cursor").value="0";
    e("play").textContent="Tạm dừng";timer=setInterval(()=>{
      e("cursor").value=String(Number(e("cursor").value)+1);render();
      if(Number(e("cursor").value)>=30)stop();
    },135);render();
  });
  e("cursor").addEventListener("input",()=>{stop();render();});
  for(const id of ["case","logsrc","sersrc","dagsrc"])e(id).addEventListener("change",()=>{stop();render();});
  render();
}
