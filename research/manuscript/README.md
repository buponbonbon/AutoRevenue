# Applied Sciences working draft

Read [main.pdf](main.pdf) and [supplementary.pdf](supplementary.pdf). The journal submit template prints “submitted to” automatically. No submission has taken place. Author identity, affiliation, correspondence, funding, contributions, competing interests, AI disclosure and archival release need author verification.

The original monitoring study was developed on a separate research branch (local manuscript revision 4cb7366). The added analyses use main revision 0e46d6e. See [confirmation](../SIGNAL_CONFIRM_REPORT.md) and [offline replay](../MULTISOURCE_REPLAY_REPORT.md). The repository on this branch contains the two workflow studies. It does not bundle all earlier HTTP experiments.

## Reproduce the additional analysis

Run `python research/manuscript/audit.py` at the repository root. The script reads the archived evaluation traces. It checks all integer cutoffs from 0 through 30 ms and prints five summaries. The 20 ms time was set by AS-REPLAY-01. Source ordering was examined after observing the results. No live savings or statistical independence across cutoffs are assumed. At equal prices the saving is 71/304 relative to reading both sources after graph filtering. A withheld source remains available for a later lookup at the same logical instant.

## Overlap assessment

A targeted title search of the [arXiv mirror](https://github.com/guanqun-yang/ArxivDB/tree/ea5d4e1afa73ecf756f8144cac464b3951f3f07c/data) combined multimodal and multi-source terms with microservice diagnostics and root causes. The broad expression also matched unrelated terms in JSON lines. Selected abstracts were inspected. [Eadro](https://arxiv.org/abs/2302.05092) already combines telemetry for troubleshooting. [EviRCA](https://arxiv.org/abs/2609.19825) separates evidence retrieval and reasoning. Neither abstract serves as a matched scheduling benchmark. Boolean short-circuiting and cost-based predicate ordering are established techniques. The additional contribution is a checkable stopping rule for these particular missing-source fallbacks and a measured change of preferred order across time. No priority or SOTA claim is justified. Full-text coverage remains incomplete.

## Build

Use pdfLaTeX and BibTeX via latexmk for each root file. The [mirror](https://github.com/xiuliyouran/MDPI_Template_LaTex/tree/ffbf51549846d7e7d9b4173fce894519c8f2fefb) contains the March 2024 MDPI class and bibliography style. The draft uses applsci, article and submit. Converted PDF logos support compilation without shell escape. Check the [current author instructions](https://www.mdpi.com/journal/applsci/instructions) before submission. Direct retrieval was blocked in the build environment.

## AS-ACCESS-02

[Internal protocol](LOCK.md) was committed at 96cd823 before capture. From this directory run `python access.py` and `python access.py extra` in a disposable working copy with Python 3.11+ on Linux. These replay access.jsonl.gz and replace measurements.csv and extra.csv respectively. For independent capture start without the archive and run `python access.py capture` first. CPU scheduling affects the inputs and timings. The independent capture uses the same synthetic generator family. No external service is contacted.

B is both raw streams, L and P request one first, S packs two independent two-bit codes per trace, F uses a joint encoder. K sends four counters or flags, A sends one byte per code. CPU instrumentation uses the sum of two process clocks read across a control exchange before and after each batch. Control traffic is excluded from size. Compare within each run. Raw arms passed as specified for the S contrast. Neither K nor A was a locked comparator. S uses fewer bytes but more mean CPU than K and A in both follow-up sets. No deployment recommendation follows.

### Prior work and scope

The targeted supplementary screen matched 21 title-pattern records in the 2011–2026 mirror above using alternatives functional compression, coding for computing, distributed function computation, predicate ordering, stochastic Boolean function evaluation, distributed scalar quantization for computing and communication complexity of simultaneous messages. Selected abstracts only. [Malak](https://arxiv.org/abs/2204.11927) uses characteristic graphs to distinguish inputs. [Rezwan et al.](https://arxiv.org/abs/2210.14819) already use functional compression for distributed control. [Zong et al.](https://arxiv.org/abs/2606.24672) optimize acquisition in Boolean evaluation. Treat the distinct-row proof as an application of established principles. The precise width change concerns a specific missing-data rule, full Cartesian support, a known urgent task and zero-error separate deterministic encoders. It excludes correlated support, average-length coding, free availability flags and interaction. It concerns the binary recommendation alone. No claim of first discovery.
