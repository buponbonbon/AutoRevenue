# AS-INTEGRITY-01

Internal protocol before capture. Can an untrusted refusal hint delay a workflow? Test moving the refusal check to the trusted worker at dispatch. This requires a worker that knows its admission state before computation and can reply immediately. Keep terminal-only, periodic polling, and a silent worker-side fast refusal as controls. Also test fast refusal with advisory polling. No remote targets.

Use signal_confirm graph IDs 200–231, four families, seed 72398, two lane assignments, two local processes, original critical ordering and hashes. Six scenarios per group. Healthy, early and late refusal, fabricated refusal on a healthy lane after 5 ms, concealed early refusal, stale early refusal timestamped 10 ms back. Only synthetic hints change. The admission gate and terminal channel remain trusted. Fail immediately only in fast arms on actual rejection. The cost counter charges the attempted task even on fast rejection.

Primary endpoint is pooled nearest-rank verified workflow P95 on early and late faults. Require 5% improvement of silent fast rejection over each original arm and a positive lower 95% paired family-stratified group bootstrap (10000 draws, seed 175). Healthy P95 and aggregate CPU growth must be at most 3% in point estimates. Require correct outputs, no early child, at most one rejection per lane. Security stress is secondary, report each scenario and compare false-hint P95 to healthy. Interpret results only as single-host experiments on injected admission failures. No claim of original invention for fail-fast behavior.

## AS-INTEGRITY-02 independent extension

The 32-group pilot failed both interval gates. Before collecting additional outcomes freeze one larger repetition on disjoint graph IDs 300–427, seed 8175 for order. Same scenarios, endpoint, controls, thresholds and bootstrap. Do not combine samples or select the better run. The 17 ms condition may end before onset. Report exposure separately and retain all trials. The 5–8 ms delay penalty is imposed by design. Failure handling cannot establish a gain for services unable to reject before computation. No further resizing.
