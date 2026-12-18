# Applied Sciences working draft

Read [main.pdf](main.pdf) and [supplementary.pdf](supplementary.pdf). The journal submit template prints “submitted to” automatically. No submission has taken place. Author identity, affiliation, correspondence, funding, contributions, competing interests, AI disclosure and archival release need author verification.

The original monitoring study was developed on a separate research branch (local manuscript revision 4cb7366). The added analyses use main revision 0e46d6e. See [confirmation](../SIGNAL_CONFIRM_REPORT.md) and [offline replay](../MULTISOURCE_REPLAY_REPORT.md). The repository on this branch contains the two workflow studies. It does not bundle all earlier HTTP experiments.

## Reproduce the additional analysis

Run `python research/manuscript/audit.py` at the repository root. The script reads the archived evaluation traces. It checks all integer cutoffs from 0 through 30 ms and prints five summaries. The 20 ms time was set by AS-REPLAY-01. Source ordering was examined after observing the results. No live savings or statistical independence across cutoffs are assumed. At equal prices the saving is 71/304 relative to reading both sources after graph filtering. A withheld source remains available for a later lookup at the same logical instant.

## Overlap assessment

A targeted title search of the [arXiv mirror](https://github.com/guanqun-yang/ArxivDB/tree/ea5d4e1afa73ecf756f8144cac464b3951f3f07c/data) combined multimodal and multi-source terms with microservice diagnostics and root causes. The broad expression also matched unrelated terms in JSON lines. Selected abstracts were inspected. [Eadro](https://arxiv.org/abs/2302.05092) already combines telemetry for troubleshooting. [EviRCA](https://arxiv.org/abs/2609.19825) separates evidence retrieval and reasoning. Neither abstract serves as a matched scheduling benchmark. Boolean short-circuiting and cost-based predicate ordering are established techniques. The additional contribution is a checkable stopping rule for these particular missing-source fallbacks and a measured change of preferred order across time. No priority or SOTA claim is justified. Full-text coverage remains incomplete.

## Build

Use pdfLaTeX and BibTeX via latexmk for each root file. The [mirror](https://github.com/xiuliyouran/MDPI_Template_LaTex/tree/ffbf51549846d7e7d9b4173fce894519c8f2fefb) contains the March 2024 MDPI class and bibliography style. The draft uses applsci, article and submit. Converted PDF logos support compilation without shell escape. Check the [current author instructions](https://www.mdpi.com/journal/applsci/instructions) before submission. Direct retrieval was blocked in the build environment.
