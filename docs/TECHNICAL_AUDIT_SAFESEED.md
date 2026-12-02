# Technical Audit Report — SafeSeed (`EXP-001`)

**Audit Date:** 2026-11-28  
**Scope:** Security, detection precision/recall, synthetic replacements, and compliance claims.

## 1. Critical Findings & Remediations
1. **Public Default HMAC Key (HIGH):** `safeseed-default` was hardcoded as the default salt, allowing dictionary/rainbow-table reversal of hashed emails/IPs.
   - *Fix:* Generate a cryptographically random ephemeral salt (`secrets.token_hex(16)`) per run when `--salt` is not explicitly provided, and require an explicit `--salt` for cross-file referential integrity.
2. **Unsupported Compliance Claims (HIGH):** Previous docs referenced GDPR/HIPAA/PCI compliance rulebooks. Regex-based scrubbing is **pseudonymization/masking**, NOT guaranteed anonymization or regulatory certification.
   - *Fix:* Removed all GDPR/HIPAA/PCI certification claims. Scoped documentation to: *"Deterministic regex-based pseudonymization and secret masking for staging/AI-prompt hygiene."*
3. **False Positives in Phone/Card Detection (MEDIUM):** Unconstrained digit regexes can match timestamps, IDs, or order numbers.
   - *Fix:* Added Luhn checksum validation for credit card numbers before masking, and stricter phone formatting boundaries.
4. **CLI vs Web Behavioral Inconsistency (MEDIUM):** Web demo used static replacement (`user_anon@example.test`) while CLI used HMAC.
   - *Fix:* Documented the difference clearly in `web/index.html` (web demo = quick single-pass masking; CLI = deterministic salted pseudonymization).
5. **Adversarial & Unicode Testing (MEDIUM):** Added adversarial test cases (Unicode names, malformed JSON/CSV, non-card 16-digit IDs, secret tokens) in `tests/test_safeseed.py`.
