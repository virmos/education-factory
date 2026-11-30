# Domain, Brand, Content Rights, and Market Reconnaissance

**Status:** decision support for the Web Science design package. Not legal advice.
**Prepared:** 2026-11-21. All web sources accessed 2026-11-21 unless stated.
**Product:** Web Science, working domain `chamhoctomo`.
**Answers:** Q1 (domain and suffix), Q11 (rights, privacy, child safety), the Classroom part of Q2, and the sequencing part of Q12.
**Repository context:** `docs/science-web/MASTER-PROMPT.md`, `docs/system-design/08-security-privacy-governance.md`, `docs/implementation/legal-operational-intake.json` (status `PENDING_INPUT`), `README.md` (synthetic-only; no real learner collection authorized).

**Confidence legend**
- **High** — official text or direct verification, and no material contrary practice found.
- **Medium** — official text plus inference, or authoritative summary plus inconsistent practice.
- **Low** — single secondary source, registrar marketing, or an untested assumption.

**What this document is not.** It is not a clearance opinion, a tax opinion, or a substitute for Vietnamese counsel. Every question flagged for counsel must be answered in writing before real learner data, public content, or a paid school contract.

---

## 0. Bottom line

1. **The brief's `.edu.vn` premise needs three corrections.** There is no lawyer requirement. The governing text does not restrict `.edu.vn` to licensed schools; it restricts it to agencies, organisations, and enterprises "operating in education and training". And `.edu.vn` is *cheaper* than `.com.vn` at the registry. The real barrier is activity-based eligibility, document-based registrar enforcement, and revocation if eligibility lapses.

2. **Recommended primary domain: `chamhoctomo.vn`.** Register `chamhoctomo.com.vn` and `chamhoctomo.com` defensively. Add `chamhoctomo.on.vn` only if the "digital learning" descriptor is useful. Treat `chamhoctomo.edu.vn` as a conditional, later, non-primary asset.

3. **The name appears available but is not cleared.** Exact-phrase web search returns no relevant use, and the candidate domains did not resolve on 2026-11-21. That is weak evidence. "Chăm học" is a descriptive Vietnamese phrase, `chamhoc.vn` is prior use in the same field, and "Chạm Edu" exists. File a composite word-plus-device mark, not the bare word.

4. **Do not publish HMH-derived content.** Article 25(1)(c) of the IP Law gives a narrow teaching-illustration exception that can plausibly cover a closed, access-controlled classroom pilot. It does not cover a public question bank, a school-wide scanned library, or an open self-serve product.

5. **"AI-generated" does not cure derivative rights.** A NotebookLM question set produced from the book remains book-derived. Google disclaims ownership of outputs; it does not grant rights in the underlying source.

6. **Child data law is now live and specific.** Law 91/2025/QH15, Decree 356/2025/ND-CP, and Decree 330/2026/ND-CP apply. Age gating, legal-representative consent, DPIA, cross-border filing, and 72-hour breach notification are operational obligations, not policy prose. Photo upload is the highest-risk feature.

7. **Google Classroom cannot do what the brief implies.** The Classroom API cannot create quiz assignments, and it cannot write grades into coursework a teacher created in the Classroom UI. Add-ons can, but require paid Workspace for Education tiers. Ship "Share to Classroom" plus CSV/XLSX import-export first.

8. **Go to market school-first for about twelve months.** The HMH book-following segment is small and rights-constrained. The public KHTN segment is large, crowded, and price-sensitive. Use schools for controlled validation and trust; open self-serve as a limited second surface, not the launch channel.

9. **Nothing here relaxes the repository's boundary.** The current build remains synthetic-only. This report does not authorize real learner data, public redistribution, vendor outreach, or an outcome claim.

---

## 1. Decision table

| ID | Decision | Recommendation | Evidence | Confidence | Reopen trigger |
|---|---|---|---|---|---|
| D1 | Primary suffix | `chamhoctomo.vn` (second level, no sector gate) | Circular 48/2025 Art 5; fee schedule; no eligibility test for `.vn` second level | High on rules, Medium on trust effect | Three or more target schools make `.edu.vn` a written procurement requirement |
| D2 | Pursue `.edu.vn` now | No. Defer 6–12 months; never let it block launch | Art 5(3)(c) is activity-based, but registrar practice demands education documents; Art 11(1)(c) forces return if eligibility lapses | Medium | Written VNNIC or registrar confirmation of eligibility, plus two reference customers |
| D3 | Registrant of record | The company legal entity, not the founder; registrar lock, 2FA, auto-renew, five-year term | Registrar identity verification and eKYC requirements; domain is a company asset | High | Corporate restructuring or investment |
| D4 | Defensive set | `.com.vn` and `.com` redirect to primary; optional `.on.vn` for a campaign or redirect | Typo-squatting and brand protection; `.on.vn` explicitly covers digital learning | Medium | A partner or investor requires a different global domain |
| D5 | Brand filing | Composite mark (word plus distinctive device) in Classes 41 and 42; add 9 and 16 later | "Chăm học" is descriptive; `chamhoc.vn` is prior use in education; exact term has no indexed use | Medium | Clearance search finds a conflicting registered or well-known mark |
| D6 | HMH content | No public use. Internal reference only. Seek a written licence or permission before any digitisation | HMH terms prohibit copying, modification, derivative works, and distribution; IP Law Art 25 is narrow | High on risk, Medium on the pilot exception | A signed HMH licence or permission letter |
| D7 | Singapore book | Do not scan or reproduce. Identify publisher and rights holder first | File not present in the repository; publisher unknown; scanning and AI extraction would be reproduction plus derivative work | High | Rights holder identified and a licence negotiated |
| D8 | NotebookLM | Use as an authoring aid for internal drafts only; keep prompts and source logs; rewrite with human authorship | Google does not claim output ownership but requires rights to upload; output may reproduce source expression | High | Counsel confirms a clean provenance method for generated items |
| D9 | Photo upload | Ship only after DPIA, consent, moderation, EXIF stripping, retention, and no face recognition; default off for open users | Law 91/2025 Art 24; Decree 356/2025; Decree 330/2026 | High on obligation, Medium on sensitive-data classification | Counsel opinion on face images and biometric classification |
| D10 | Cross-border AI | Assume every foreign model API is a transfer; file Form 09 within 60 days, or use in-country inference | Law 91/2025 Art 20; Decree 356/2025 Arts 17–18; Decree 330/2026 Art 56 | Medium-High | A genuinely anonymised pipeline is validated by counsel |
| D11 | Classroom dependency | Do not depend on it. Ship Share-to-Classroom and CSV/XLSX first; CourseWork API second; add-on only for a paying Education Plus account | Classroom API supports three of four coursework types; grades only for app-created work; add-ons need paid tiers | High | A district with Education Plus signs and requests embedded grading |
| D12 | Website licensing | Treat as a specialised education website (no ICP licence); avoid public social features until a notification or licence is obtained | Decree 147/2024 Art 20 and Art 24(2); social-network thresholds in Art 24(6) | Medium | Public peer discussion, feeds, or open profiles are added |
| D13 | AI law | Classify before launch; assume at least medium risk, possibly high for automated scoring; notify the Ministry of Science and Technology if medium or high | Law 134/2025/QH15; Decree 142/2026/ND-CP | Medium | The Prime Minister's high-risk list is published or counsel classifies the system |
| D14 | Online sales | If self-serve payment is enabled, plan a Ministry of Industry and Trade e-commerce notification and consumer disclosures | Law 122/2025/QH15; Decree 248/2026/ND-CP | Medium | Sales remain contract-and-invoice only |
| D15 | Data residency | Prefer a Vietnam region for student data; if abroad, complete the transfer dossier before the first transfer | Law 91/2025 Art 20; Decree 53/2022 scope | Medium | A school contract requires in-country hosting |
| D16 | GTM sequence | School-first pilots for 12 months; open self-serve as a limited second surface | Market structure, rights constraints, child-data risk | Medium | A cleared public content set and a scalable consent flow exist |

---

## 2. Vietnamese domain rules

### 2.1 The governing instruments

| Instrument | Status | What it controls |
|---|---|---|
| Law on Telecommunications 2023 (Luật Viễn thông) | In force | Framework for internet resources and domain names |
| Decree 147/2024/ND-CP | Issued 2024-11-09, effective 2024-12-25 | Internet services, online information, domain registration conditions, website and social-network classification |
| Circular 48/2025/TT-BKHCN | Issued 2025-12-25, effective 2026-02-10 | Current detailed rules for `.vn` management, structure, registration, verification, return, and revocation |
| Circular 10/2025/TT-BTC | In force | State fees for `.vn` registration and maintenance |
| Decree 115/2025/ND-CP | In force | Auction and administrative procedures referenced by the circular |

Circular 48/2025 is the current framework; the earlier Circular 24/2015/TT-BTTTT is partially superseded. VNNIC now sits under the Ministry of Science and Technology, not the former Ministry of Information and Communications.

### 2.2 Eligibility by suffix

| Suffix | Who may register (text of the rule) | Practical test | Trust signal | Main risk |
|---|---|---|---|---|
| `.vn` (second level) | Any organisation or individual, domestic or foreign, subject to naming rules | Company registration or identity verification; no sector test | High national identity; short and brand-like | Premium pricing for short names; no sector signal |
| `.com.vn` | Organisations and individuals in commercial or service activity | Company registration; straightforward | High; explicitly commercial | Longer; no education signal |
| `.edu.vn` | **Only agencies, organisations, and enterprises operating in education and training** | Registrar demands evidence of education activity; practice varies | Highest perceptual education signal | Eligibility is activity-based but enforced by documents; return required if eligibility lapses |
| `.on.vn` | Organisations and individuals in online activity, e-commerce, **digital learning**, and technology-platform services | Company registration; no education licence | Low awareness; new suffix | Little user recognition; weak trust signal today |
| `.io.vn` | Technology applications, platforms, and services | Company registration | Moderate with developers | Not a parent-facing signal |
| `.ai.vn` | AI-related activities and services | Company registration | Moderate with technologists | Not an education signal |
| `.com` | Global, any registrant | Registrar terms | Global; familiar | Perceived as foreign or generic in Vietnam |

Key textual points:

- Circular 48/2025 Article 5(3)(c): `EDU.VN` is "only for agencies, organisations, and enterprises operating in the field of education and training" (chỉ dành cho cơ quan, tổ chức, doanh nghiệp hoạt động trong lĩnh vực giáo dục, đào tạo). Individuals are excluded. The rule is activity-based, not licence-based on its face.
- Article 5(3)(s): `ON.VN` is explicitly for "online activities, e-commerce, digital learning, and service development on technology platforms". This is the most honest suffix for a digital-learning product that is not a school.
- Article 6(2)(c): the registrant must be the correct subject under the circular.
- Article 11(1)(c): a `.vn` domain must be returned when the registrant "no longer is a subject eligible under Article 5(3)". This is a live strategic risk for a company that might pivot or drop its education business line.
- Article 8: online registration requires a digital signature or electronic identity verification; the registrar must respond within three working days of a complete application.
- Article 15: VNNIC publishes WHOIS data, including registrant name, registration and expiry dates, registrar, and status.

**Direct answer on `.edu.vn`.** It is not formally restricted to licensed schools. The text is activity-based: an agency, organisation, or enterprise operating in education and training. In practice, registrars ask for an establishment decision, an operating licence, or a business registration showing education activity, and the 2024 VNNIC guidance tightened that review. Individuals may no longer register new `.edu.vn` names; individual registrations made before 2026-02-10 continue to the end of their term. A company that is not a school can qualify on the text, but it should not assume it will pass the registrar. Get the answer in writing before paying.

**Direct answer on newly formed and foreign-owned companies.** A newly formed Vietnamese company can generally register `.vn`, `.com.vn`, and `.on.vn` as soon as it has an enterprise registration certificate. A Vietnamese company with foreign shareholders can do the same; no nationality bar was found in Circular 48/2025, though investment-law conditions for the education activity are a separate question. For `.edu.vn`, the test is evidence of education and training activity, not the age of the company or the nationality of its shareholders. A foreign company without a Vietnamese entity can use a foreign registrar for `.vn`, but an `.edu.vn` registration without a Vietnamese education footprint is unlikely.

### 2.3 Documents, verification, and timelines

| Step | `.vn` / `.com.vn` / `.on.vn` | `.edu.vn` |
|---|---|---|
| Registrant identity | Enterprise registration certificate or equivalent; legal representative; administrator ID; digital signature or eKYC | Same, plus evidence of education and training activity |
| Typical education evidence | Not required | Registrar practice: enterprise registration with education lines, establishment decision, or operating licence. Nhan Hoa states a business licence is required and describes a school-type naming convention. A separate provider guide describes notarised establishment or education licence copies. Practice is not uniform. |
| Naming review | Structure, prohibited phrases, no fake news or social-network implication | Same, plus VNNIC guidance that a domain containing a school name must belong to that institution |
| Registrar handling | Online or in person; three working days for a decision | Same, plus document review; often 1–3 working days at the registrar, longer if VNNIC queries |
| Activation | Usually same day to three working days | Usually one to five working days; plan for a week |
| Term | 1–50 years | 1–50 years; registrars commonly offer 1–10 years |
| Renewal | Auto-renew; 30-day grace, then server hold, then release | Same |

The 2024 VNNIC enforcement letter (2060/VNNIC, 21 June 2024) told registrars to tighten `.edu.vn` checks, apply eKYC to individual registrants, complete registration files on VNNIC's system, and require that a domain containing a school, department, or education agency name belong to that exact entity. This is the operational origin of the "licensed institution" folklore. It is stricter than the circular's text but weaker than a statute.

One further practical risk: Nhan Hoa describes a `school-type-name-locality.edu.vn` convention. If a registrar enforces that convention, a product brand such as `chamhoctomo.edu.vn` may be rejected even when the company is eligible, because the name does not identify a school. The circular itself does not prescribe that structure. Confirm the naming rule in writing as part of the same eligibility question.

### 2.4 Costs

State fees are set by Circular 10/2025/TT-BTC. Registrar retail prices add service margin and VAT.

| Suffix | State registration fee | State annual maintenance | Indicative retail first year | Indicative retail renewal | Five-year indicative total |
|---|---|---|---|---|---|
| `.vn` second level | 100,000 VND | 350,000 VND | about 450,000 VND | about 650,000 VND | about 2.3–3.3 million VND |
| `.com.vn` | 100,000 VND | 250,000 VND | about 400,000–650,000 VND | about 650,000 VND | about 2.0–3.3 million VND |
| `.edu.vn` | 50,000 VND | 100,000 VND | about 300,000–500,000 VND | about 300,000–500,000 VND | about 1.5–2.5 million VND |
| `.on.vn` | 100,000 VND | 250,000 VND | not consistently listed | not consistently listed | about 1.3–1.5 million VND at state rates |
| `.com` | Registrar-set | Registrar-set | about 145,000–350,000 VND promotional | about 350,000–450,000 VND | about 1.5–2.2 million VND |

The English VNNIC fee page still shows an older 150,000 VND annual fee for `.edu.vn`. The Vietnamese registration guidance, citing Circular 10/2025/TT-BTC, shows 100,000 VND. Use the Vietnamese page and confirm at checkout.

**Implication:** cost is not a reason to avoid `.edu.vn`. A five-year `.edu.vn` costs less than a five-year `.vn`. The reasons to avoid it are eligibility risk, revocation risk, and the possibility that a commercial product presenting itself as an educational institution misleads users.

### 2.5 Foreign ownership and newly formed companies

| Scenario | `.vn` / `.com.vn` / `.on.vn` | `.edu.vn` |
|---|---|---|
| Newly formed Vietnamese company | Generally yes, after enterprise registration; use the enterprise registration certificate and legal representative | Possible only if it can evidence education and training activity. A new company with education in its business lines may pass, but registrars may demand an operating licence or establishment decision. Ask the registrar in writing before paying. |
| Vietnamese company with foreign shareholders | Yes. No nationality restriction found in Circular 48/2025. The domain is registered to the Vietnamese entity. | Same activity test. Foreign ownership may attract extra document scrutiny, but no domain-specific nationality bar was found. Counsel should confirm investment-law conditions for the education activity itself. |
| Foreign company with no Vietnamese entity | Possible through a foreign registrar; registrars typically require business registration, administrator ID, and a signed contract | Theoretically possible if it operates in education in Vietnam; practically unlikely without a Vietnamese education footprint. Low confidence. |

Two further points:

- A registrant with a Vietnamese address must file through a Vietnamese registrar. A registrant with a foreign address may use a Vietnamese or foreign registrar.
- The circular regulates the domain, not the education business. Foreign-investment conditions for education services are a separate question and are outside this report.

### 2.6 What the brief gets wrong

| Brief claim | Correct position | Consequence |
|---|---|---|
| "`.edu.vn` requires a company with a lawyer" | No lawyer is required by the circular. A lawyer may help assemble evidence, but the requirement is an eligible registrant plus identity verification and registrar diligence. | Budget legal help only if the registrar rejects the file or the company needs an eligibility opinion. |
| "`.edu.vn` is restricted to licensed educational institutions" | The text is activity-based: agencies, organisations, and enterprises operating in education and training. Registrar practice often demands a licence or establishment decision. Enforcement is document-based and inconsistent. | Get written confirmation from the chosen registrar and, if possible, VNNIC before relying on eligibility. |
| "`.com.vn` is simpler but less authoritative" | `.com.vn` is simpler. The authority difference is perceptual, not a Google ranking factor. Many Vietnamese edtech vendors sell to schools on `.vn` or `.com.vn`. | Do not pay an eligibility premium for a signal that procurement teams do not formally require. |
| "`.edu.vn` is more expensive" | It is cheaper at the registry: 50,000 VND registration and 100,000 VND per year, versus 100,000 and 250,000 for `.com.vn`. | The trade-off is risk, not cost. |

### 2.7 Consolidated comparison

| Suffix | Eligibility | Trust perception | Indicative five-year cost | Timeline | Best use |
|---|---|---|---|---|---|
| `.vn` | Any organisation or individual; no sector test | High national identity; short and brand-like | 2.3–3.3 million VND retail | Same day to 3 working days | Primary brand and app |
| `.com.vn` | Organisations and individuals in commercial activity | High; explicitly commercial | 2.0–3.3 million VND retail | Same day to 3 working days | Defensive redirect, procurement familiarity |
| `.edu.vn` | Agencies, organisations, and enterprises operating in education and training; individuals excluded; registrar demands education evidence | Highest education signal, but can imply school affiliation | 1.5–2.5 million VND retail | 1–5 working days, longer if documents are queried | Conditional school-facing asset only |
| `.on.vn` | Organisations and individuals in online activity, e-commerce, digital learning | Low awareness; new suffix | About 1.3–1.5 million VND at state rates | Same day to 3 working days | Optional campaign or descriptor |
| `.io.vn` | Technology applications, platforms, services | Moderate with developers; weak with parents | About 0.1 million VND at state rates; retail higher | Same day to 3 working days | Developer or API brand, not parent-facing |
| `.com` | Any registrant | Global and familiar; perceived as foreign or generic in Vietnam | 1.8–2.3 million VND retail | Minutes to 1 day | Defensive and international |

Costs are indicative and exclude VAT, registrar promotions, and premium names. State fees are lower; registrar retail adds service margin.

### 2.8 Availability check for `chamhoctomo`

Checks performed on 2026-11-21:

| Check | Result |
|---|---|
| DNS A record, `chamhoctomo.vn` | NXDOMAIN |
| DNS A record, `chamhoctomo.com.vn` | NXDOMAIN |
| DNS A record, `chamhoctomo.edu.vn` | NXDOMAIN |
| DNS A record, `chamhoctomo.on.vn` | NXDOMAIN |
| DNS A record, `chamhoctomo.com` | NXDOMAIN |
| HTTP response on `.vn`, `.com`, `.com.vn` | No connection |
| Exact-phrase web search | No relevant indexed use |
| GitHub and YouTube handles | 404 |
| Facebook and TikTok handles | Returned HTTP 200, but these platforms return 200 for missing pages; not conclusive |

**Interpretation:** the names appear unregistered or registered but unconfigured. NXDOMAIN is not proof of availability. Confirm at a VNNIC-accredited registrar's WHOIS immediately before purchase, and buy the same day.

---

## 3. Domain strategy

### 3.1 Portfolio

| Role | Domain | Purpose | Priority | Notes |
|---|---|---|---|---|
| Primary | `chamhoctomo.vn` | Canonical brand, marketing, app, email | P0 | Register five years; enable auto-renew and registrar lock |
| Defensive | `chamhoctomo.com.vn` | Redirect to primary; email alias; procurement familiarity | P0 | 301 to primary; keep for the life of the brand |
| Defensive | `chamhoctomo.com` | Global and typo protection | P1 | Redirect; use for international counsel or investors if needed |
| Optional | `chamhoctomo.on.vn` | Digital-learning descriptor; campaign microsite | P2 | Only if a campaign needs it; redirect otherwise |
| Conditional | `chamhoctomo.edu.vn` | School-facing trust signal | P3 | Only with written eligibility confirmation; never the primary |
| Not recommended | `.io`, `.ai`, `.net`, `.org` | Developer or generic signals | — | Defensive only if cheap; no parent-facing value |

If the team prefers `.com.vn` over `.vn` for familiarity, the rest of the strategy applies with the two suffixes swapped; the important decision is not to make `.edu.vn` the primary.

Why not `.edu.vn` as primary:

- Eligibility can be challenged, and Article 11(1)(c) requires return if the registrant stops qualifying.
- A commercial vendor presenting itself with a school-only suffix can confuse parents about who operates the service.
- The suffix does not create a Google ranking advantage. Registrar blogs assert an SEO benefit; no official Google or VNNIC source supports it.
- If a school partner wants an `.edu.vn` address, the cleaner pattern is a subdomain of the school's own domain, not a vendor-owned `.edu.vn`.

**Cross-document alignment.** The current `docs/science-web/HLD.md` draft uses `app.chamhoctomo.com.vn` and `www.chamhoctomo.com.vn`. If D1 is accepted, the canonical origin becomes `.vn` and the `.com.vn` hosts become 301 aliases. Because the HLD already separates `app.` and `www.`, this is a configuration change, not an architecture change. Update the HLD in the same change that accepts this decision. If an `.edu.vn` is later obtained, use it as an alias for the class tenant as the HLD proposes; do not move the canonical origin to it.

### 3.2 Subdomain plan

| Host | Purpose | Cookie policy | Indexing | TLS |
|---|---|---|---|---|
| `chamhoctomo.vn` (apex) | 301 to `www` | None | Redirect only | Standard |
| `www.chamhoctomo.vn` | Marketing, public curriculum pages, legal pages | Analytics only, consent-gated | Index | Standard |
| `app.chamhoctomo.vn` | Authenticated student and teacher application | Host-only session cookie, `Secure`, `HttpOnly`, `SameSite=Lax` | `noindex` | Standard |
| `api.chamhoctomo.vn` | JSON API | No cookies; bearer tokens | `noindex` | Standard, CORS allowlist |
| `static.chamhoctomo.vn` | Immutable assets, images, video segments | None | `noindex` | Standard, long cache |
| `{tenant}.chamhoctomo.vn` | Enterprise tenant entry, optional | Host-only; never `Domain=.chamhoctomo.vn` | `noindex` | Wildcard certificate |
| `admin.chamhoctomo.vn` | Internal operations | Host-only, SSO, IP allowlist | `noindex` | Standard |
| `status.chamhoctomo.vn` | Incident communication | None | Index | Standard |
| `docs.chamhoctomo.vn` | Help centre, API docs | None | Index | Standard |
| `trust.chamhoctomo.vn` | Security, privacy, subprocessor, rights register summary | None | Index | Standard |
| `mail.chamhoctomo.vn` | MX and sending only | Not applicable | Not applicable | SPF, DKIM, DMARC |

Tenancy rules:

- Start with path-based tenancy on `app.` (`/s/{school}`). It is simpler, cheaper, and avoids per-tenant DNS and certificate failure modes.
- Move to subdomain tenancy only when a school contract requires branded entry or when cookie isolation between tenants becomes a measured risk.
- Never use DNS as the tenant isolation boundary. Authorisation and row-level security remain server-side.
- Do not set a cookie on the parent domain. A `Domain=.chamhoctomo.vn` cookie would leak across tenants and across the marketing site.
- Use `__Host-` cookie prefixes where the cookie does not need to be shared across subdomains. A `__Host-` cookie cannot set `Domain`, which is the desired default.
- For the API, prefer short-lived bearer tokens and refresh tokens bound to the app origin. This removes CSRF from the API surface and keeps the static host cookie-free.

### 3.3 DNS and email hygiene

- Registrar lock, registry lock if offered, 2FA on the registrar account, and a role account rather than a personal mailbox.
- Auto-renew on, with a payment method that does not expire silently.
- DNSSEC, CAA restricted to the certificate authorities in use, and a documented DNS change process.
- SPF with `-all`, DKIM rotation, DMARC moving to `p=reject`, MTA-STS and TLS-RPT.
- Keep `chamhoctomo.com.vn` as a sending alias for at least twelve months after any migration.
- Monitor certificate transparency for unexpected issuance.

### 3.4 Migration path from `.com.vn` to `.edu.vn`

Even though `.edu.vn` is not recommended as primary, the path must be designed so that a later switch is a configuration change, not a rewrite. The same steps apply if the starting primary is `.vn` rather than `.com.vn`.

1. **Keep both domains registered for overlapping terms.** Never let the old domain lapse during or after migration.
2. **Put product surfaces on neutral subdomains.** `app.`, `api.`, and `static.` are labels that can be re-parented to a new registrable domain. Do not hardcode the registrable domain in content, emails, or QR codes.
3. **Centralise the canonical origin.** One configuration value per environment, used for links, redirects, cookies, OAuth callbacks, and email templates.
4. **Plan session invalidation.** A move to `.edu.vn` is a different registrable domain, so existing sessions cannot be carried by a cookie. Use a short-lived, single-use migration token or require re-login. Do not attempt to copy session cookies across domains.
5. **Issue new certificates and pre-provision DNS.** Add the new host records at least 72 hours before the switch. Keep the old certificate valid for the redirect period.
6. **Switch with 301s, not 302s.** Redirect every old host and path to the equivalent new URL. Preserve query strings for deep links.
7. **Update external dependencies.** OAuth redirect URIs, payment gateway callbacks, webhook endpoints, email authentication, school allowlists, and any printed QR codes.
8. **Run both domains in parallel for at least 90 days.** Serve the old domain as a redirect and keep email aliases active.
9. **Search Console change of address.** Submit the change, keep both sitemaps, and monitor index coverage for 90 days.
10. **Retire the old domain only after 12 months.** Keep it registered defensively even after retirement. A lapsed education domain is a phishing and impersonation risk.

If an `.edu.vn` presence is required earlier, prefer a school-owned subdomain, for example `science.{school}.edu.vn`, CNAME'd to the application. That gives the school-branded trust signal without transferring brand ownership or exposing the company to `.edu.vn` eligibility risk. It requires the school to control its DNS, delegate a CNAME, and accept the certificate process.

---

## 4. Brand and trademark position

### 4.1 What a quick search found

| Check | Result | Weight |
|---|---|---|
| Exact term `chamhoctomo` in web search | No relevant results | Weak positive |
| Candidate domains | NXDOMAIN on 2026-11-21 | Weak positive |
| GitHub, YouTube handles | 404 | Weak positive |
| Facebook, TikTok handles | Inconclusive HTTP 200 | No weight |
| Near term `chamhoc.vn` | Resolves to a hosted IP; described in a 2012 launch post as a primary-school learning social network | Material prior use in the same field |
| Near term "Chạm Edu" | An education-psychology unit uses "Chạm" in its name | Minor |
| Official IP Vietnam database | Not queried successfully during this research | Gap |

This is an availability screen, not a clearance search. It does not cover registered marks, pending applications, company names, unregistered but well-known marks, foreign marks with Vietnamese protection, or social handles.

### 4.2 Distinctiveness

The name reads naturally as "chăm học, tò mò" — studious, curious. That is a good disposition for a science-practice product. It is also a descriptive phrase in the education field, which is the legal problem.

"Chăm học" is a common Vietnamese phrase meaning "studious" or "diligent in study". Under Article 74 of the IP Law, a sign that is descriptive of the goods or services, or that has become customary in the relevant field, is not protectable as a trademark on its own. A bare word mark for education services is therefore a weak filing.

"Tò mò" ("curious") adds a distinct conceptual layer, and the full string `chamhoctomo` is not a standard phrase. That helps, but it does not guarantee registrability. The realistic filing is a composite mark: the word in a distinctive typeface plus a device element that can stand alone as the brand.

Practical consequences:

- Do not build the brand on the assumption that the word alone is defensible.
- Use a consistent stylised lockup and a distinctive colour or symbol.
- Keep evidence of first use, campaigns, and customer references. Unregistered well-known status is difficult to prove and should not be the plan.
- Avoid `chamhoc` alone as a trademark or domain. It is descriptive and already used.

### 4.3 Filing plan

| Item | Recommendation | Indicative cost | Timeline |
|---|---|---|---|
| Classes | 41 (education and training), 42 (software, SaaS, technology services) first; 9 (downloadable software) and 16 (printed materials) later | State fee about 1.36 million VND per class for up to six products or services; attorney fees about 2–5 million VND per class | 12–18 months to registration; substantive examination commonly 6–9 months |
| Mark type | Composite word plus device | Included above | Same |
| Search | Commission a professional Vietnamese clearance search before filing | 2–5 million VND | 1–2 weeks |
| Madrid | Not needed for a Vietnam-first product; consider later for regional expansion | Counsel quote | Months |

Filing does not require a lawyer, but a Vietnamese IP agent is normal. The official fee is modest; the expensive part is a conflict, an opposition, or a rebrand. Expect the examiner to require a disclaimer of the descriptive word element; the device and the stylisation carry the distinctiveness.

### 4.4 Limitations to state in the decision record

- No access to the official IP Vietnam search database during this research.
- No common-law or unregistered-use search beyond web search.
- No company-name registry search.
- No check of Vietnamese-language variants, diacritics, or phonetic equivalents beyond the obvious.
- No check of app store names or social handles beyond the samples above.

**Recommendation:** keep `chamhoctomo` as the working brand, but treat the trademark as unresolved until a professional clearance search and filing are complete. Do not print large quantities of branded material before filing.

---

## 5. Content rights

### 5.1 Framework

**Repository reality check.** The content-assets audit in `docs/science-web/recon/content-assets.md` found that none of the named assets — the Science Dimensions book, the `Science Syllabus Dimension 24 25`, `Book Yến soạn.xlsx`, the quiz link set, the NotebookLM Word export, or the Google Classroom forms — is present in the working tree. The only textbook scans actually in the repository are four Vietnamese mathematics PDFs, recorded in `ml/source_intake.json` with `training_rights: UNCONFIRMED` and `training_eligible: false`. They must not be relabelled as the science book. The analysis below is therefore conditional: it states the rights position for each asset if the team introduces it. The repository already carries rights-aware source records in `ml/source_intake.json` and `ml/source_register_v1.json`, plus rights checks in `src/khtn/library/retention.py` and `src/khtn/domain/content_publication.py`; the recommendation is to consolidate those into one product-level register, not to start from zero.

Vietnam's copyright regime is a civil-law system with a closed list of exceptions. There is no general "fair use" doctrine equivalent to United States law. The relevant provisions are:

- **IP Law 50/2005/QH11**, as amended by 36/2009/QH12, 42/2019/QH14, 07/2022/QH15, and 131/2025/QH15. Law 131/2025 is effective 2026-04-01. Article 25 was not amended.
- **Article 25(1)(c)**: reasonable use of a published work to illustrate lectures, publications, performances, recordings, or broadcasts for teaching. This may include provision on an internal computer network, provided technical measures ensure that only the learners and teachers in that session can access the work.
- **Article 25(1)(đ)**: reasonable quotation of a work, without distorting the author's meaning, for commentary, introduction, or illustration in one's own work; for journalism, periodicals, broadcasts, or documentaries.
- **Article 25(2)**: the three-step test. The use must not conflict with normal exploitation, must not unreasonably prejudice the legitimate interests of the author or rights holder, and must attribute the author and source.
- **Article 25(3)**: the exceptions do not apply to architectural works, plastic works, or computer programs.
- **Berne Convention Article 10(1)**: quotation is mandatory, subject to fair practice and attribution.
- **Berne Convention Article 10(2)**: member states may permit use by way of illustration in teaching, to the extent justified by the purpose, compatible with fair practice, with attribution. Vietnam has been a member since 2004-10-26.
- **Enforcement**: civil remedies, administrative sanctions, and criminal liability for serious commercial infringement. The existence of a teaching exception does not make a school or vendor immune from a claim; the burden is on the user to stay inside the exception.

The decisive question is not "is this for education?" It is "is this a limited illustration inside a closed teaching session, or is this a reproduction or derivative work that substitutes for the market for the original?"

### 5.2 Use-scenario analysis

| Scenario | Likely permitted? | Reasoning | Practical control |
|---|---|---|---|
| Teacher reads from a purchased HMH copy in class | Yes | Ordinary use of a lawfully acquired copy | Keep the purchased copy; no scanning |
| Teacher projects one page during a lesson | Likely yes | Teaching illustration, limited portion, attribution | Record the page and session; do not record or redistribute |
| Teacher posts a chapter PDF to a closed class space for one lesson | Arguable | Article 25(1)(c) permits internal-network teaching use with access limited to that session; a whole chapter may fail the three-step test | Limit to the excerpt needed; access list tied to the class; expiry; no download |
| School-wide scanned library of the book | No | Reproduces the work for a broader audience and substitutes for purchase | Prohibit; remove |
| Public question bank derived from the book's items | No | Derivative work and reproduction; competes with the original | Prohibit; rewrite from learning outcomes |
| AI-generated questions produced from the book | No, if substantially derived | The AI output is still a derivative or reproduction; "generated" is not a rights event | Internal drafts only; human rewrite; provenance log |
| Short quotation with attribution in an explanation | Likely yes | Article 25(1)(đ) quotation | Keep it short; attribute author, title, publisher, page |
| Book images in public phenomenon pages | No | Reproduction and communication to the public | Licence or replace with cleared media |
| Vietnamese translation of the book for public use | No | Translation is an exclusive right | Licence required |
| Using the book to understand scope and then writing original items | Likely yes, if independently written | Ideas and methods are not protected; expression is | Independent drafting; no close paraphrase; review for substantial similarity |
| Internal pilot with no public access and no redistribution | Lower risk, not zero | Article 25(1)(c) plus school permission | Written pilot agreement; access control; retention; no AI training |

### 5.3 Rights matrix

| Asset | Best-understood owner | Permitted use today | Public risk | Action and owner |
|---|---|---|---|---|
| HMH Science Dimensions student edition | HMH or its licensors | Personal review of a purchased copy | High | No digitisation. Request a written licence or permission. Product and legal. |
| HMH teacher edition, assessment bank, answer keys | HMH or its licensors | Personal review by the purchasing teacher | High | Treat as the most restricted asset. No copying into the product. Product and legal. |
| HMH trademarks, cover art, characters | HMH | Descriptive reference only | High | No logo, cover, or trade dress use. Do not imply affiliation. Brand owner. |
| `Science Syllabus Dimension 24 25` | School, teacher, or HMH-derived, unclear | Internal curriculum planning | Medium | Obtain a written ownership and permission statement from the school or teacher. Content lead. |
| NotebookLM question drafts | Unclear; Google disclaims output ownership | Internal drafting | High if book-derived | Keep prompts and source logs; rewrite with human authorship; do not publish as-is. Content lead. |
| Word exports and Google Classroom forms | Teacher or school; underlying items may be HMH-derived | Internal use by the creating teacher | High if republished | Import only items with a recorded origin; default to quarantine. Content lead. |
| Singapore book and `Book Yến soạn.xlsx` | Unknown publisher or compiler | Internal reference only | High | Identify publisher, ISBN, and rights holder before any use. Do not scan. Legal. |
| Teacher-authored original items | Teacher or school, depending on employment and contract | Use under a written contributor licence | Low if truly original | Contributor agreement with warranty, licence, and indemnity. Product and legal. |
| Phenomenon photos and video from the web | Various | None beyond link-out | High | Replace with owned, licensed, CC0, or public-domain media; keep a media rights register. Content lead. |
| AI-generated explanations and images | Unclear; likely thin or no copyright | Internal draft and reviewed publication | Medium | Human review, provenance, no imitation of a living artist or a protected character. Content lead. |
| Student-uploaded photos | Student or family; personal data | Only for the requested feedback | High | Consent, purpose limitation, moderation, EXIF stripping, short retention, no training. Privacy owner. |
| Teacher-uploaded documents | Teacher or school | Only for the uploading tenant | Medium | Upload terms, warranty, takedown, tenant isolation. Product and legal. |
| Product code, item schema, taxonomy | Company | Commercial use | Low | Employment and contractor IP assignment. Founder. |
| Brand name and logo | Company, subject to clearance | Commercial use | Medium | Composite trademark filing in Classes 41 and 42. Founder. |

### 5.4 Internal pilot versus public redistribution

| Dimension | Internal pilot | Public or open self-serve |
|---|---|---|
| Audience | Named class, named teacher, authenticated | Anyone, including search engines |
| Access control | Class-scoped allowlist; technical measures; expiry | No practical limit |
| Amount of third-party expression | Short excerpt needed for the lesson | Must be zero without a licence |
| Attribution | Visible author, title, publisher, page | Same, plus a rights notice |
| AI use | Drafting aid; no training on the source | Only cleared content; no source-derived output |
| Retention | Short; delete at pilot end | Governed by the public content policy |
| Rights basis | Article 25(1)(c) plus school permission | Licence or original content only |
| Failure mode | Takedown and school escalation | Public claim, platform notice, regulator action |

The line is crossed by any of the following: removing the class allowlist, indexing pages, allowing downloads, letting parents share links publicly, using the content to train or fine-tune a model, or turning the item bank into a product feature that substitutes for the book.

### 5.5 What "AI-generated" changes, and what it does not

It changes authorship evidence. It does not change derivative-work analysis.

- Google's Gemini Notebook (formerly NotebookLM) terms say Google will not claim ownership of generated content, but also say: respect copyright, do not share copyrighted content without the necessary rights. Uploading the book is the user's responsibility.
- A question that paraphrases a book's item, uses its data, or follows its unique sequence may be a derivative work even if a model wrote the words.
- Vietnamese law does not clearly protect AI-only output for lack of human authorship. That is a reason not to rely on owning the output; it is not a defence against the book owner's claim.
- The safe method is independent creation: extract the learning outcome, close the book, write the item, then review for substantial similarity. Keep the outcome code, the author, the date, and the review record.

### 5.6 Rights register

Maintain one register as the source of truth. Minimum fields:

| Field | Purpose |
|---|---|
| Asset ID and version | Stable reference for every item and media file |
| Title and type | Book, item bank, image, video, dataset, form |
| Owner and rights holder | Legal entity, not just an author name |
| Source and acquisition date | Purchase, licence, school contribution, web |
| Licence type and scope | Territory, duration, media, translation, derivatives, sublicensing |
| Permitted uses | Internal pilot, classroom, public, marketing |
| Restrictions | No AI training, no redistribution, no translation |
| Attribution string | Exact text to display |
| Evidence file | Contract, invoice, permission email, screenshot |
| Review owner and next review | Accountability |
| Status | Cleared, pending, blocked, expired |

Suggested initial entries: the HMH student and teacher editions, the syllabus, the NotebookLM bank, the Classroom forms, the Singapore book, each phenomenon media asset, and the contributor agreements.

### 5.7 Takedown process

The timelines below are proposed service levels, not statutory deadlines. Statutory deadlines apply where a court, regulator, or platform rule sets one.

1. **Channel.** A dedicated `rights@` mailbox and a web form, linked from the footer and the trust page.
2. **Acknowledge.** Within two business days.
3. **Triage.** Within five business days: identify the asset, the claimant, the basis, and the affected tenants.
4. **Disable.** Within ten business days for a credible claim. Immediate disable for a court order, a regulator request, or an apparent child-safety issue.
5. **Notify.** Inform the affected school and teacher, with the reason and the scope.
6. **Counter-notice.** Allow a written counter-notice with evidence of ownership or licence.
7. **Record.** Log the notice, decision, evidence, and restoration or removal.
8. **Root cause.** Update the rights register, the contributor terms, or the ingestion gate.
9. **Preserve evidence.** Keep the notice and the decision record for the limitation period.
10. **Report.** Quarterly summary to the product owner: notices, removals, restorations, and recurring sources.

If the product hosts user content at scale, align the process with Decree 147/2024 intermediary duties: designate a contact point, act on authority requests within the statutory window, and keep logs. Those duties apply most clearly to telecom, hosting, and social-network providers; a closed classroom tool is a different case, but the operational discipline is the same.

---

## 6. Child data and privacy

### 6.1 Instruments that apply

| Instrument | Status | Relevance |
|---|---|---|
| Law 91/2025/QH15 on Personal Data Protection (PDPL) | Passed 2025-06-26; effective 2026-01-01 | Core statute: consent, children, cross-border transfer, rights, DPO, DPIA, breach |
| Decree 356/2025/ND-CP | 2025-12-31 | Detailed implementation: DPIA, transfer dossier Form 09, DPO, rights, security |
| Decree 330/2026/ND-CP | 2026-08-19; effective 2026-08-19 | Administrative sanctions for cybersecurity and personal-data violations, including child-data fines |
| Law on Children 102/2016/QH13 | In force | Child is under 16; parental role; child-rights principles |
| Civil Code 91/2015 | In force | Guardianship and legal representation |
| Education Law 43/2019/QH14 | In force | School responsibilities and learner records |
| Circular 09/2021/TT-BGDĐT | In force, as amended | How schools organise online teaching in general education; school-side platform responsibility |
| Circular 08/2025/TT-BGDĐT | 2025-05-12; effective 2025-07-01 | Education record retention: periodic tests 2 years; class result summaries 10 years; other records vary |
| Law 134/2025/QH15 on Artificial Intelligence | Passed 2025-12-10; effective 2026-03-01 | Risk classification, transparency, human oversight, incident reporting, conformity assessment |
| Decree 142/2026/ND-CP | Effective 2026-05-01 | AI Law implementation: classification, notification portal, high-risk list, incident timing |
| Decree 147/2024/ND-CP | Effective 2024-12-25 | Website and social-network classification, content duties |
| Cybersecurity Law 24/2018/QH14 and Decree 53/2022/ND-CP | In force | Data localisation for listed sectors; security duties |
| Law on E-commerce 122/2025/QH15 and Decree 248/2026/ND-CP | Effective 2026-07-01 | Online selling, notification, consumer disclosures |
| Law on Consumer Protection 19/2023/QH15 | In force | Distance contracts, transparency, unfair practices |

### 6.2 The child-data baseline

Decree 13/2023/ND-CP was the prior personal-data regime. It was replaced by Law 91/2025/QH15 and Decree 356/2025/ND-CP with effect from 2026-01-01. References to Decree 13 in older policies, vendor contracts, or school templates should be treated as stale. The substantive principles are similar, but the filing mechanics, child-data rules, and penalties are not.

- A child is a person under 16.
- For a child under 7, the father, mother, or legal representative exercises the data subject's rights.
- For a child aged 7 to under 16, the law requires the consent of the child **and** the legal representative in order to publish or disclose information about the child's private life or personal secrets.
- Decree 330/2026 penalises processing a child's data without the simultaneous consent of the child and the representative, except in the cases where consent is not required by law. This is broader than the literal publication wording of Article 24. Treat it as a double-consent expectation for ordinary processing until counsel says otherwise.
- Controllers must stop processing and delete or destroy the data when consent is withdrawn or a competent authority requests it.
- Decree 330/2026 also penalises failure to run an age-verification process before processing a child's data. A self-declared "I am over 18" checkbox is not a control.

### 6.3 Obligations by processing activity

| Activity | Data | Legal basis | Consent | Retention | Cross-border | Notes |
|---|---|---|---|---|---|---|
| Account creation | Name, email or phone, role, school | Contract or consent | Guardian consent for under-16; child assent where required | Account life plus 30 days | If hosted abroad, transfer dossier | Age gate at first step |
| Class roster import | Student name, class, school identifier | School contract; school as controller | School provides notice; guardian consent where required | School year plus 90 days, or contract | School's Google Workspace or our host | Do not import more than the class needs |
| Practice answers | Answers, timestamps, item IDs | Contract; educational purpose | Notice plus guardian consent | 12 months default; 24 months if assessment evidence | In-country storage preferred; scrubbed inference only | No free-text personal data in analytics |
| Assessment evidence | Scores, rubric, teacher comments | School contract | School notice; guardian consent where required | 24 months default; 5 years only if the school designates it a record | Same as above | Distinguish practice from evidence |
| Photo upload | Image, caption, optional question | Consent | Guardian plus child assent; explicit photo consent | 30 days after feedback unless saved; 12 months if saved | In-country storage preferred; foreign model only with a transfer dossier | EXIF strip, MIME check, malware scan, moderation, no face recognition |
| AI feedback | Prompt, response, item context | Contract; consent for any personal data | Notice; guardian consent | 30 days; no training | Assume transfer | Human review before consequential use |
| Teacher comments | Comment text, student reference | School contract | School notice | School year plus 90 days | Same as above | Private by default; no public feed |
| Analytics | Event names, counts, timings | Legitimate interest or consent | Notice; opt-out where required | 12 months | Aggregated only | No content, no free text, no advertising IDs |
| Marketing to parents | Email, phone, campaign data | Consent | Separate, unbundled consent | Until withdrawal | ESP may be abroad | No marketing to children; no ads in the learning surface |
| Breach records | Incident data | Legal obligation | Not applicable | 5 years | Not applicable | 72-hour notification to the authority |

The repository currently defaults to five years for answers and evaluations. That is longer than a practice product needs. Keep five years only where a school contract makes the product part of the official record; otherwise use 12–24 months and make the retention configurable per tenant.

### 6.4 Photo upload: the highest-risk feature

A photo can contain a child's face, a home interior, a location, a school uniform, or a third party. The following controls are the minimum for a defensible design:

- **Purpose limitation.** The photo exists to answer "what is the essence of this?" It is not a profile picture, an identity check, or training data.
- **Consent.** A specific photo-upload consent, separate from the general terms, with a plain Vietnamese explanation of what is stored, for how long, and who sees it.
- **Age gate.** Determine the user's age before the first upload. Route under-16 users through the guardian consent flow.
- **Pre-upload checks.** Strip EXIF and GPS; reject unsupported MIME types; enforce a size limit; scan for malware; block SVG and executable formats.
- **Moderation before the model call.** A classifier plus a human review queue for ambiguous cases. Do not send an unreviewed image to a foreign model.
- **No face recognition.** Do not identify, verify, or age-estimate a child from a photo. If a face is incidental, blur or crop it before storage where the learning task does not require it.
- **No free-text personal data.** Ask for a science question, not a name, address, or school.
- **Retention.** Default 30 days after the feedback is delivered. A student may save the feedback; the image itself should not persist indefinitely.
- **Access.** The student, the assigned teacher, and the moderation role. No school-wide or cross-tenant access.
- **Deletion.** A one-tap delete, plus deletion on consent withdrawal.
- **Vendor terms.** No training on uploaded images; no human review by the model vendor; retention zero or the shortest available; a data processing agreement.

If a face image is used to identify or verify a child, it becomes biometric data and a sensitive-data question. The product should not do that.

### 6.5 Cross-border processing

Law 91/2025 Article 20 treats all three of the following as a cross-border transfer:

- data stored in Vietnam is transferred to a storage system abroad;
- a Vietnamese entity transfers data to an entity abroad;
- a Vietnamese or foreign entity uses a platform outside Vietnam to process data collected in Vietnam.

Using a foreign LLM API, a foreign cloud region, a foreign analytics tool, or a foreign support desk can therefore be a transfer. The mechanism is not an adequacy decision or standard contractual clauses. It is a self-prepared impact assessment dossier on Form 09, filed with the A05 Department of the Ministry of Public Security within 60 days of the first transfer, supported by a binding contract and the organisation's policies. The assessment is updated every six months when there is a new purpose, controller, processor, or third party, and immediately on specified changes.

Penalties under Decree 330/2026 Article 56 include fines of 30–100 million VND for dossier and contract failures, and 1–5% of prior-year Vietnam revenue where a missing or misdeclared transfer leads to a leak of Vietnamese citizens' data at scale.

Practical options, in order of friction:

1. **In-country inference.** Host an open model or a licensed model in a Vietnamese region. No transfer for that flow. Higher engineering cost, lower legal friction.
2. **Foreign model with a scrubbed payload.** Send only item IDs, answer text stripped of identifiers, and no images. If the payload is genuinely non-personal, the PDPL may not apply; the burden is to prove that, not to assert it.
3. **Foreign model with personal data.** Full transfer dossier, contract, notice, consent where required, and a 72-hour incident path.

The repository design already prefers in-country primary hosting and scrubbed inference payloads. That is the right default. It should be recorded as a decision with a test, not as an assumption.

### 6.6 Controller and processor roles

| Party | Likely role | Consequence |
|---|---|---|
| School | Controller for student records and class rosters | Sets purpose, provides notice, handles rights requests |
| Company | Processor for school-provided data; controller for account, billing, and marketing data | Needs a data processing agreement, subprocessor list, and instructions |
| Teacher | Authorised user, not a controller | Must not upload data beyond the school's instructions |
| Model vendor | Processor or subprocessor | Contract, no training, retention, security, transfer support |
| Hosting vendor | Processor or subprocessor | Region, access controls, breach notification |

The split is not settled by the labels. A vendor that decides the purposes of its own analytics or product improvement may be a controller for that processing. Counsel should approve the allocation before the first school contract.

### 6.7 Uncertain points that require counsel

- Whether the double-consent rule applies to all processing of a 7–16-year-old's data, or only to publication of private life.
- Whether a school can consent on behalf of parents, or whether separate guardian consent is always required.
- Whether an incidental face in a science photo is sensitive personal data.
- Whether a "scrubbed" payload is truly anonymised.
- Whether Decree 53/2022 data localisation applies to an education platform. Education is not in the listed sectors, but a regulator could take a different view.
- Whether a closed teacher-student comment feature is a social network under Decree 147.
- Whether automated scoring is on the Prime Minister's high-risk AI list.
- Whether a foreign parent company's access to a Vietnamese database is a transfer.
- Whether the product is a "trang thông tin điện tử cung cấp dịch vụ chuyên ngành" (specialised website) or something else under Decree 147.

---

## 7. Google Classroom and Google Forms

### 7.1 What is technically possible

| Capability | Classroom API | Classroom add-on | Share button | Forms API | CSV fallback |
|---|---|---|---|---|---|
| Read courses and rosters | Yes, with scopes and user consent | Yes | No | No | No |
| Create an assignment with a link to our practice set | Yes | Yes | Yes | No | No |
| Create a quiz assignment | **No** | Partly: add-ons can attach content and grades to teacher-created work; quiz creation may still require the Classroom UI | No | Creates a Form, not a Classroom quiz assignment | Teacher creates manually |
| Create short-answer or multiple-choice questions | Yes | Yes | No | Yes | No |
| Read submissions for work we created, or for a Form the teacher shares | Yes, for work we created | Yes | No | Yes, with the form owner's consent | Export from Classroom |
| Write grades to work we created | Yes | Yes | No | Form grades, not Classroom gradebook | Import CSV |
| Write grades to work a teacher created in the UI | **No** | Yes | No | No | Import CSV |
| Access attachments on teacher-created work | **No** | Yes | No | No | Manual |
| Be discoverable in the Classroom UI | No | Yes | Yes | No | No |
| Work on free Workspace for Education Fundamentals | API may work with verification | **No**, requires Education Plus or Teaching and Learning Upgrade | Yes | Yes | Yes |

The Classroom API supports three of the four coursework subtypes: assignments, short-answer questions, and multiple-choice questions. Quiz assignments are not supported for creation through the API. Grades can only be set for coursework the application created programmatically; the API cannot write into a teacher's existing quiz assignment.

### 7.2 Contractual limits

The Google Classroom API Terms of Service add restrictions on top of the general API terms:

- Do not sell, resell, lease, or provide the functional equivalent of the Classroom service or Classroom data.
- Do not serve advertising or process Classroom data for advertising.
- Do not reverse engineer the service.
- Do not build a substitute or similar service.
- The developer is responsible for compliance with FERPA, COPPA, and other applicable law, including parental consent.

For a Vietnamese product, the last point is a reminder, not a Vietnamese law. Vietnamese child-data law applies independently.

There are also OAuth verification and security-review costs. Classroom scopes that expose student work are sensitive; a public app should expect Google verification, and possibly a CASA security assessment if restricted scopes are involved. Published figures vary widely by scope and assessor: one Google verification page cites 500–4,500 USD for its own context, while vendors and developer reports describe higher annual costs for broader scopes. Treat the number as a 1,000–10,000 USD planning range with annual reassessment, not as a quote.

### 7.3 Recommended integration architecture

**Phase 1 — no dependency on Classroom APIs; optional Forms import.**

- A "Share to Classroom" button that creates a link-based assignment.
- A CSV/XLSX item import template for the teacher's existing bank.
- A CSV grade export that the teacher imports into the Classroom gradebook.
- A deep link from Classroom into the practice set, with a signed, short-lived return token.
- A printable/PDF fallback for low-connectivity classes.
- A Forms API import path for teachers who own the Form: `forms.get` with `forms.body.readonly` to read items, and `forms.responses.readonly` to read responses, with explicit per-form consent. If the teacher cannot grant access, use the CSV/XLSX export instead.

**Phase 2 — CourseWork API for teachers who author in our app.**

- OAuth consent with the minimum scopes: `classroom.courses.readonly`, `classroom.coursework.students`, `classroom.rosters.readonly` only if roster import is needed.
- Create an assignment with a link material to the practice set.
- Read submissions and set grades only for coursework our project created.
- Never attempt to modify teacher-created coursework.

**Phase 3 — add-on only on evidence.**

- Build a Classroom add-on only when a paying school on Education Plus or the Teaching and Learning Upgrade requests embedded grading.
- Budget for Google review, a paid Workspace tier on the school side, and the add-on maintenance burden.

### 7.4 Import-file fallback specification

| File | Direction | Required columns | Rules |
|---|---|---|---|
| Item import | In | `external_id`, `stem`, `type`, `option_a` to `option_d`, `correct`, `explanation`, `lo_code`, `grade`, `domain`, `difficulty`, `source_ref` | UTF-8 with BOM for Excel; reject duplicate `external_id`; quarantine rows with a missing `lo_code`; no macros |
| Media manifest | In | `asset_id`, `item_id`, `file_name`, `alt_text`, `rights_status`, `attribution` | Reject any asset without `rights_status=cleared` |
| Response export | Out | `class_id`, `assignment_id`, `student_external_id`, `item_id`, `response`, `score`, `max_score`, `submitted_at` | One row per item response; pseudonymised student ID by default |
| Grade export | Out | `student_email`, `grade` | Classroom-compatible; teacher reviews before import; never auto-import |
| Rights register export | Out | `asset_id`, `owner`, `licence`, `scope`, `expiry`, `evidence_ref` | For internal audit and school due diligence |

The import path must be idempotent. A teacher who imports the same Word or CSV twice should get a preview and a duplicate report, not a duplicated bank.

### 7.5 What not to promise

- Do not promise that a teacher's existing Google Forms quizzes will sync automatically.
- Do not promise grade write-back to teacher-created assignments.
- Do not promise that Classroom works offline.
- Do not promise that a school's Google Workspace plan includes add-ons.
- Do not promise that Google's terms permit advertising or resale.

---

## 8. Go-to-market sequencing

### 8.1 Market facts that shape the choice

| Fact | Figure | Implication |
|---|---|---|
| K-12 schools, 2025–2026 | About 25,067 total: 11,678 primary, 8,124 lower secondary, and the remainder upper secondary and other institutions | Large, fragmented, budget-constrained |
| Preschools | About 14,820 | Adjacent, not the first market |
| Students | About 23–25 million learners across the system, depending on the counting scope | Volume, but low willingness to pay per seat |
| Public-school science subject | KHTN (integrated science) in lower secondary, under the 2018 curriculum | The open segment must align to KHTN, not to HMH |
| HMH Science Dimensions | A US curriculum; likely used in some international and bilingual programmes in Vietnam; no public data on its Vietnam installed base | The book-following segment is narrow and English-medium |
| School platforms | VnEdu, SMAS, Google Classroom, Microsoft Teams, Zalo | Integration reality, not a greenfield |
| Consumer edtech | Hocmai, Vuihoc, OLM, Azota, Shub, VietJack | Crowded, price-sensitive, content-heavy |

The brief combines two very different markets: an international-school book-following class and an open Vietnamese KHTN audience. They can share an item model, but not a go-to-market motion, a price, or a rights position.

Two implications follow. First, language: the HMH segment is English-medium, the public KHTN segment is Vietnamese-medium; a single UI with language-specific content packs is the likely compromise. Second, grade band: start with grades 6–8 KHTN, where the 2018 curriculum is stable and the grade-9 entrance-exam pressure is lower; treat grade 9 and upper secondary as later expansions.

### 8.2 School-first versus open-first

| Dimension | School-first | Open-first |
|---|---|---|
| Time to first revenue | 3–9 months | 6–18 months |
| Customer acquisition cost | High per school, low per student | Low per visit, high per paying user |
| Trust barrier | High; procurement, data protection, references | Medium; brand, reviews, word of mouth |
| Content rights | Controlled pilot under Article 25(1)(c) | Must be fully cleared before launch |
| Child-data risk | Contained by school agreement and class scope | Large, anonymous, consent-heavy |
| Feedback quality | High; teachers and classes | Noisy; self-selection |
| Support burden | Scheduled, relationship-led | 24/7, self-serve |
| Revenue durability | Annual contracts, renewal | Subscriptions, churn |
| Regulatory exposure | School as controller helps | Company as controller for most data |

**Recommendation:** school-first for the first 12 months, with an open surface that is deliberately limited.

The time and cost ranges in the table are planning assumptions, not measurements from comparable Vietnamese products.

### 8.3 Sequence and gates

**Phase 0 — now to 2026-12 (no real data).**

- Register the domain portfolio and file the trademark.
- Complete the rights register and remove any HMH-derived item from the public build.
- Write the privacy notice, consent flow, DPIA scope, and retention schedule.
- Produce the website classification memo and the AI classification memo.
- Keep the repository synthetic-only. No outreach or real learner data.

**Gate 0:** counsel has answered the blocking questions (at minimum Q1, Q4, Q5, and Q8); the rights register shows no public-use asset in "pending"; the DPIA and transfer analysis are approved.

**Phase 1 — 2027 Q1 to Q2 (design partners).**

- 3–5 teachers in 1–2 schools; one international or bilingual programme using Science Dimensions, one public KHTN school.
- Written pilot agreement, data processing agreement, and a no-publication clause.
- Original items only. HMH used as a scope reference, not as a source.
- Measure teacher review time, item quality, and student usability. Do not claim learning gains.
- Trust assets: pilot protocol, privacy notice, security summary, named school sponsor.

**Gate 1:** two consecutive pilots with teacher review time within the protocol's pre-registered threshold and no P0 safety or rights incident.

**Phase 2 — 2027 Q3 to Q4 (paid school deployment).**

- Annual school licence, per-teacher or per-student.
- Classroom integration via Share button and CSV. CourseWork API only if a school asks for it.
- Sở GD&ĐT awareness where required by the school; school-level procurement.
- ISO 27001 gap assessment, penetration test, status page, incident runbook.
- Publish a trust page: subprocessors, hosting region, retention, rights policy.

**Gate 2:** three paying schools, a renewal, and a completed security assessment.

**Phase 3 — 2028 (open self-serve).**

- Free practice with original KHTN items; account optional.
- Guardian consent and age gate for accounts; no ads; no public profiles.
- Paid tier for parents only after a clear value demonstration.
- E-commerce notification if online payment is enabled.
- Content moderation and takedown at public scale.

**Gate 3:** a cleared public content set, a working consent flow at scale, and a support model that does not depend on the founders.

### 8.4 Trust signals

| Audience | Must-have signals | Nice-to-have signals |
|---|---|---|
| School leadership | Legal entity and tax code; signed DPA; DPIA summary; hosting location; security controls; pilot agreement; teacher training; references; invoice; SLA; exit and data export | ISO 27001; independent penetration test; Sở GD&ĐT endorsement; case study |
| Teachers | Curriculum mapping to KHTN 2018; item quality review; low preparation time; Vietnamese interface; printable fallback; clear answer explanations | Community of practice; co-author credit; training webinars |
| Parents | Vietnamese privacy notice; guardian consent; no ads; no public profile; teacher oversight; clear "not affiliated with HMH" statement; deletion request; support channel | Free tier; progress report; transparency report |
| Regulators | Website classification memo; AI classification and notification; e-commerce notification; content moderation policy; breach process; DPO contact | Independent audit; ISO certification |

Trust is not a suffix. A `.vn` domain with a signed DPA, a named school, and a working consent flow beats an `.edu.vn` domain with none of those.

### 8.5 Pricing and procurement notes

- Public schools buy through contracts and invoices, often at the school or district level. Budget cycles follow the school year and the calendar year. Practitioner assumption, not a verified rule: a September start is usually too late to create a new budget line for that school year.
- A self-serve card payment creates e-commerce, consumer-protection, and invoicing obligations that a B2B contract does not.
- Per-teacher pricing is easier to justify than per-student in a school with irregular device access.
- A free pilot with a written scope is normal. An unlimited free pilot is a support cost with no commitment.
- Do not bundle the HMH book. It is not ours to bundle.

---

## 9. Compliance checklist

### 9.1 Must

| ID | Obligation | Basis | Evidence | Owner |
|---|---|---|---|---|
| M1 | Register the primary domain in the company's legal name | Circular 48/2025; registrar verification | Domain record, enterprise certificate | Founder |
| M2 | Enable registrar lock, 2FA, auto-renew, and role-account ownership | Security baseline | Registrar screenshot, access register | Engineering |
| M3 | Maintain a rights register before any public content | IP Law Art 25; HMH terms | Register with evidence files | Content lead |
| M4 | Remove HMH-derived items from any public build | IP Law; HMH terms | Content audit, item provenance | Product |
| M5 | Publish a Vietnamese privacy notice and consent flow | Law 91/2025; Decree 356/2025 | Notice URL, consent record schema | Privacy owner |
| M6 | Run an age gate before processing a child's data | Decree 330/2026 | Age-gate test, flow diagram | Product |
| M7 | Complete a DPIA before real learner data | Law 91/2025; Decree 356/2025 | DPIA document, approval | Privacy owner |
| M8 | File the cross-border transfer dossier if any foreign processing occurs | Law 91/2025 Art 20; Decree 356/2025 | Form 09, filing receipt | Privacy owner |
| M9 | Sign a data processing agreement with each school | Law 91/2025; school contract | Signed DPA | Legal |
| M10 | Operate a 72-hour breach notification process | Law 91/2025; Decree 356/2025 | Runbook, contact list, drill record | Security |
| M11 | Publish and enforce a retention schedule | Law 91/2025; Circular 08/2025 | Schedule, purge job, audit log | Privacy owner |
| M12 | Implement photo-upload controls: EXIF strip, MIME check, malware scan, moderation, no face recognition, short retention | Law 91/2025; child-safety design | Test evidence, moderation log | Engineering |
| M13 | Classify the AI system, notify the Ministry of Science and Technology if medium or high risk, and complete conformity assessment if high risk | Law 134/2025; Decree 142/2026 | Classification file, portal receipt, assessment record | Product and legal |
| M14 | Document the website classification: specialised education website, not a news site or social network | Decree 147/2024 | Classification memo | Legal |
| M15 | If online sales are enabled, complete the e-commerce notification and consumer disclosures | Law 122/2025; Decree 248/2026 | Notification receipt, terms | Commercial |
| M16 | Operate a takedown and rights-claim process | IP Law; Decree 147/2024 | Process, log, SLA evidence | Legal |
| M17 | File the trademark application for the composite mark | IP Law | Filing receipt | Founder |

### 9.2 Should

| ID | Obligation | Why | Owner |
|---|---|---|---|
| S1 | Register `.com.vn` and `.com` defensively | Typo-squatting, brand protection | Founder |
| S2 | Complete an ISO 27001 gap assessment | School security questionnaires | Security |
| S3 | Commission an independent penetration test | School and investor diligence | Security |
| S4 | Meet WCAG 2.2 AA for student and teacher surfaces | Public-sector accessibility expectations; usability | Design |
| S5 | Use a written school pilot agreement with a no-publication clause | Controls rights and data risk | Legal |
| S6 | Create a content review board with teacher reviewers | Assessment validity and rights provenance | Content lead |
| S7 | Publish a status page and incident communication template | Trust during outages | Operations |
| S8 | Provide data export and exit assistance | School procurement requirement | Product |
| S9 | Sign vendor DPAs with model, hosting, email, and analytics providers | PDPL and school contracts | Legal |
| S10 | Keep a subprocessor list on the trust page | Transparency and transfer dossier support | Privacy owner |
| S11 | Use a Vietnamese hosting region for student data | Reduces transfer friction | Engineering |
| S12 | Run a tabletop breach exercise before the first paid school | Tests the 72-hour process | Security |

### 9.3 Open legal questions

| ID | Question | Why it matters | Ask |
|---|---|---|---|
| Q1 | Does a non-school edtech company "operate in education and training" for `.edu.vn`? | Determines eligibility and revocation risk | Written opinion; registrar confirmation; VNNIC query if possible |
| Q2 | Does foreign ownership change `.edu.vn` eligibility? | Affects corporate structure | Counsel and registrar |
| Q3 | Can a commercial vendor use `.edu.vn` without misleading consumers about school affiliation? | Consumer protection and brand trust | Counsel |
| Q4 | Is automated scoring on the Prime Minister's high-risk AI list? | Triggers conformity assessment and possible certification | Counsel; monitor the list |
| Q5 | Does double consent apply to all processing of 7–16-year-olds, or only publication? | Changes the consent flow and drop-off | Counsel |
| Q6 | Is a closed teacher-student comment feature a social network under Decree 147? | Triggers notification or licensing | Counsel and Ministry of Science and Technology guidance |
| Q7 | Is an incidental face in a science photo sensitive personal data? | Changes retention and moderation | Counsel |
| Q8 | Who is controller and who is processor between school and vendor? | Determines notice, rights, and breach duties | Counsel; school contract |
| Q9 | Does Decree 53/2022 localisation apply to education platforms? | Determines hosting architecture | Counsel |
| Q10 | Can HMH license the book for Vietnam, in Vietnamese, for a digital question bank? | Determines whether the book-following product is viable | Direct commercial request |
| Q11 | Who owns the Singapore book and `Book Yến soạn.xlsx`? | Determines whether any use is possible | Bibliographic and rights research |
| Q12 | Is AI-only output protectable in Vietnam? | Affects the content moat | Counsel |
| Q13 | Can a school consent on behalf of parents? | Changes the consent operating model | Counsel |
| Q14 | Is a scrubbed AI payload truly non-personal? | Determines whether a transfer dossier is needed | Counsel plus a data-flow test |

---

## 10. What would change these decisions

| Decision | Change trigger |
|---|---|
| Primary `.vn` | A school or procurement rule requires `.edu.vn` in writing; or VNNIC confirms eligibility and the company has two reference customers |
| No HMH public use | A signed licence with translation and digital rights, at a cost the unit economics support |
| School-first | A cleared public content set and a consent flow that works without school intermediation |
| Classroom fallback first | A paying district on Education Plus requests embedded grading and accepts the add-on review cost |
| In-country inference | A foreign model offers a zero-retention, Vietnam-region endpoint with a contract that satisfies the transfer rules |
| Photo upload on by default | Counsel confirms the classification and the moderation cost is funded |
| Open self-serve | The rights register is fully cleared, the DPIA is approved, and support can handle anonymous users |

---

## 11. Sources

All URLs accessed 2026-11-21.

| ID | Source | Type | URL | Used for |
|---|---|---|---|---|
| S1 | VNNIC, full text of Circular 48/2025/TT-BKHCN | Official | https://vnnic.vn/vi/van-ban-so-lieu/thong-tu-so-482025tt-bkhcn/toan-van-thong-tu-so-482025tt-bkhcn | Issue date, effective date, article structure |
| S2 | VNNIC, domain registration guidance | Regulator | https://vnnic.vn/vi/ten-mien-vn/danh-cho-chu-the/dang-ky-ten-mien/huong-dan-dang-ky-ten-mien | Eligibility, eKYC, fees, registrar process, foreign-address rule |
| S3 | VNNIC, FAQ on Circular 48/2025 | Regulator | https://vnnic.vn/vi/van-ban-so-lieu/thong-tu-so-482025tt-bkhcn/cau-hoi-thuong-gap | Individual `.edu.vn` exclusion, verification methods, WHOIS |
| S4 | VNNIC, `.vn` fee schedule | Regulator | https://vnnic.vn/en/domain-name-vn/domain-name/fee-schedule | State fees; older `.edu.vn` figure |
| S5 | VNNIC, classification of subjects under Circular 48/2025 | Regulator | https://vnnic.vn/index.php/vi/van-ban-so-lieu/thong-tu-so-482025tt-bkhcn/phan-loai-quy-dinh-doi-voi-tung-nhom-doi-tuong | Article 5(3) suffix definitions, Article 11 return rule |
| S6 | VNNIC, `.VN` ccTLD categories and lifecycle | Regulator | https://vnnic.vn/en/domain-name-vn/domain-name/cctldvn | Suffix categories, 1–50 year term, lifecycle |
| S7 | iNET, summary of VNNIC letter 2060/VNNIC (2024-06-21) | Registrar | https://helpdesk.inet.vn/blog/cap-nhat-cac-yeu-cau-khi-dang-ky-ten-mien-eduvn-ke-tu-thang-72024 | 2024 `.edu.vn` tightening, eKYC, school-name rule |
| S8 | Nhan Hoa, `.edu.vn` registration page | Registrar | https://nhanhoa.com/ten-mien/ten-mien-edu-vn.html | Registrar practice, business-licence request, naming convention, 1–3 day activation, retail price |
| S9 | Tilleke & Gibbins, Decree 147/2024 analysis | Law firm | https://tilleke.com/insights/a-closer-look-at-vietnams-decree-147-on-internet-services-and-online-information | Website and social-network licensing thresholds |
| S10 | Siglaw, website classification under Decree 147/2024 | Law firm | https://siglaw.com.vn/the-nao-la-trang-thong-tin-dien-tu.html | Article 20 categories, Article 24(2) no-licence cases, social-network thresholds |
| S11 | KPMG Vietnam, `.vn` dispute resolution under Decree 147 | Law firm | https://kpmg.com/vn/en/insights/2025/02/vietnam-new-vn-domain-name-dispute-resolution-framework.html | Domain dispute grounds and VNNIC role |
| S12 | Law 91/2025/QH15 on Personal Data Protection, official text | Official | https://vanban.chinhphu.vn/?classid=1&docid=214590&pageid=27160&typegroup= | PDPL citation |
| S13 | Decree 356/2025/ND-CP, official text | Official | https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=187276 | PDPL implementation |
| S14 | Decree 330/2026/ND-CP, official record | Official | https://chinhphu.vn/?pageid=27160&docid=219266 | Sanctions, issue date 2026-08-19 |
| S15 | LexData, children's personal data under Article 24 | Law firm | https://lexdata.vn/en/handbook/childrens-personal-data | Age tiers, double consent, Decree 330 penalties |
| S16 | LexData, cross-border data transfer | Law firm | https://lexdata.vn/en/handbook/cross-border-data-transfer/ | Article 20 cases, Form 09, deadlines, penalties |
| S17 | Luat Minh Bach, Article 25 IP Law | Law firm | https://luatminhbach.com/kien-thuc/binh-luan-dieu-25-lshtt-ngoai-le-khong-xam-pham-quyen-tac-gia.html | Article 25 text, teaching exception, three-step test |
| S18 | Law 131/2025/QH15 amending the IP Law | Legal database | https://luatvietnam.vn/so-huu-tri-tue/luat-so-huu-tri-tue-sua-doi-2025-so-131-2025-qh15-423358-d1.html | Effective 2026-04-01; Article 25 unchanged |
| S19 | Berne Convention Article 10 | Treaty text | https://www.law.cornell.edu/treaties/berne/10.html | Quotation and teaching illustration |
| S20 | WIPO, Berne accession by Vietnam | Official | https://www.wipo.int/wipolex/en/treaties/notifications/details/treaty_berne_241 | Entry into force 2004-10-26 |
| S21 | HMH, Website Terms of Use | Vendor | https://hmhco.com/policy/web-terms-of-use | No copying, modification, derivative works, distribution |
| S22 | HMH, permissions request form | Vendor | https://hmhco.com/documents/permissions-request-form | Permission route |
| S23 | Google, Gemini Notebook privacy and terms | Vendor | https://support.google.com/notebooklm/answer/17004255?hl=en | Output ownership, copyright responsibility, education data handling |
| S24 | Google, Classroom API manage coursework | Vendor | https://developers.google.com/workspace/classroom/guides/manage-coursework | Three of four coursework types; quiz assignments unsupported |
| S25 | Google, Classroom integration paths | Vendor | https://developers.google.com/workspace/classroom/guides/integration-paths/integration-paths | Share button, CourseWork API, add-on capability matrix |
| S26 | Google, Classroom API Terms of Service | Vendor | https://console.cloud.google.com/tos?id=classroom | No ads, no resale, no substitute service, FERPA and COPPA |
| S27 | Google, Forms API guides | Vendor | https://developers.google.com/workspace/forms/api/guides | Create quizzes, grading, responses |
| S28 | Google, Classroom add-ons requirements | Vendor | https://support.google.com/edu/classroom/answer/12234529?hl=en | Education Plus or Teaching and Learning Upgrade required |
| S29 | Google, import grades into Classroom | Vendor | https://support.google.com/edu/classroom/answer/6020294?hl=en | CSV grade import fallback |
| S30 | VNEN, Law on Artificial Intelligence 134/2025/QH15 and Decree 142/2026/ND-CP | Law firm | https://vnen.vn/bai-viet/luat-ai-viet-nam-2026-doanh-nghiep-can-biet | Risk tiers, notification, transition periods |
| S31 | Law on E-commerce 122/2025/QH15, official PDF | Official | https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/01/luat122.2025.qh15.pdf | E-commerce framework |
| S32 | MOET statistics for 2025–2026, press summary | Press | https://thuvienphapluat.vn/chinh-sach-phap-luat-moi/vn/ho-tro-phap-luat/thong-tin-huu-ich/116698/thong-ke-tinh-hinh-giao-duc-va-dao-tao-nam-hoc-2025-2026 | School counts |
| S33 | Circular 08/2025/TT-BGDĐT on education record retention | Official | https://luatvietnam.vn/giao-duc/thong-tu-08-2025-tt-bgddt-cua-bo-giao-duc-va-dao-tao-quy-dinh-thoi-han-luu-tru-ho-so-tai-lieu-thuoc-linh-vuc-giao-duc-va-dao-tao-400157-d1.html | Retention periods for tests and class results |
| S34 | Circular 09/2021/TT-BGDĐT on online teaching in general education | Official | https://vanban.chinhphu.vn/default.aspx?pageid=27160&docid=203106 | School-side online teaching rules |
| S35 | Decree 53/2022/ND-CP on cybersecurity | Official | https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-dinh-so-53-2022-nd-cp-quy-dinh-chi-tiet-mot-so-dieu-cua-luat-an-ninh-mang-119220819122533387.htm | Data localisation scope |
| S36 | ALTAS, EdTech ICP guidance under Decree 147 | Law firm | https://altas.vn/huong-dan-quy-trinh-xin-giay-phep-icp-cho-edtech-theo-nghi-dinh-1472024nd-cp | EdTech website classification and ICP practice |
| S37 | Google, security assessment for restricted scopes | Vendor | https://support.google.com/cloud/answer/13465431?hl=en | CASA annual assessment |
| S38 | 101domain, `.vn` registrant documents | Registrar | https://101domain.com/vn.htm | Foreign registrant documents, 2026-10-26 update |
| S39 | Vietnam Briefing, Decree 147/2024 | Press | https://vietnam-briefing.com/news/vietnams-new-internet-regulation-decree-147-2024.html | Onshore and offshore thresholds |
| S40 | HMH Science Dimensions programme page | Vendor | https://www.hmhco.com/programs/hmh-science-dimensions | Product identity and K–12 scope |

Where a law-firm summary and an official text conflict, the official text controls. Where registrar practice and the circular conflict, the circular controls in law, but the registrar controls the transaction.

---

## 12. Verification log

What was actually checked, and how:

- DNS lookup for `chamhoctomo.vn`, `.com.vn`, `.edu.vn`, `.on.vn`, `.com`, `.net`, `.org`: NXDOMAIN on 2026-11-21.
- HTTP request to `.vn`, `.com`, `.com.vn`: no connection.
- Exact-phrase web search for the brand: no relevant result.
- GitHub and YouTube handle checks: 404.
- Facebook and TikTok handle checks: HTTP 200, not conclusive.
- VNNIC fee pages: English and Vietnamese versions compared; discrepancy noted.
- VNNIC Circular 48/2025: structure, Article 5, Article 6, Article 8, Article 9, Article 11, Article 15.
- VNNIC FAQ: individual `.edu.vn` exclusion and verification methods.
- Registrar pages: Nhan Hoa and 101domain for documents, timelines, and retail pricing.
- Decree 147/2024: law-firm summaries from Tilleke, Siglaw, and KPMG for classification and thresholds.
- PDPL: official text references plus LexData summaries for children and cross-border.
- IP Law: Article 25 text plus Berne Article 10 and WIPO accession record.
- HMH: website terms and permissions page.
- Google: Classroom API, integration paths, API terms, Forms API, add-ons, grade import.
- AI Law: VNEN summary of Law 134/2025 and Decree 142/2026.
- Market: MOET-derived 2025–2026 school statistics.

What was not checked:

- VNNIC WHOIS for the exact brand at the moment of writing.
- The official IP Vietnam trademark database.
- A professional trademark clearance search.
- Any written VNNIC or registrar eligibility opinion for `.edu.vn`.
- Any communication with HMH, the Singapore book publisher, or Google.
- Any school interview, procurement document, or price benchmark.
- Any review by Vietnamese counsel.

---

## 13. What this report does not establish

- It does not establish that `chamhoctomo` is available, registrable, or clear of third-party rights.
- It does not establish that a Vietnamese edtech company is eligible for `.edu.vn`.
- It does not establish that the Article 25(1)(c) teaching exception covers any specific pilot. That is a fact-specific legal question.
- It does not establish that HMH will licence the book, or at what price.
- It does not establish that the product is a specialised website rather than a social network.
- It does not establish that the AI system is medium risk rather than high risk.
- It does not establish that any foreign model payload is anonymised.
- It does not authorise real learner data, public content, school outreach, or a commercial launch.

Those are the questions for counsel and for the first school partner. The decision record should keep them visible until they are answered in writing.
