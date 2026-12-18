# Privacy Red Team: Rules of Engagement (Template)

A privacy red team attacks systems that hold data about people, so that the weaknesses it finds can be fixed before a real adversary finds them. Unlike most security testing, the assets at risk are people: the **data subjects**, who are customers, end users or employees and who never agreed to be tested. These rules exist to make sure an exercise does more good than harm to them.

Fill in every `[bracketed]` field, and get every signature in Section 8, **before any testing begins**. Any deviation from these rules needs written approval from the signatories.

**Sources.** The structure follows the Rules of Engagement template in [NIST SP 800-115, Appendix B](https://csrc.nist.gov/pubs/sp/800/115/final) (*Technical Guide to Information Security Testing and Assessment*), whose structure NIST describes as illustrative. The privacy-specific rules (Sections 1.3, 1.5, 5.3 and 5.4, among others) build on [*Privacy Red Teams: The Why and How of an Emerging Privacy Practice*](https://medium.com/privacy-engineer/privacy-red-teams-the-why-and-how-of-an-emerging-privacy-practice-a37827ef95cf).

---

## 1. Introduction

### 1.1 Purpose

- **Organization being tested:** `[organization]`
- **Team conducting the test:** `[internal team, or external organization]`
- **Privacy objective:** `[e.g. "Measure whether the anonymization applied to dataset X resists LLM-assisted re-identification, and at what attack cost."]`

The goal is to show where privacy protections fail, so they can be fixed. Finding people is never the goal in itself.

### 1.2 Scope

State the boundaries in terms of actions and expected outcomes.

- **In scope:** `[systems, datasets, versions]`
- **Attack types authorized:** check all that apply, and list anything else.
  - [ ] Re-identification of anonymized or pseudonymized records
  - [ ] Linkage of records across datasets
  - [ ] Inference of sensitive attributes
  - [ ] Insider-access simulation: staff reaching personal data beyond their stated purpose
  - [ ] Purpose-limitation checks: whether data collected for one purpose can be used for another
  - [ ] Deletion and retention checks: whether data is really gone when a user deletes it
  - [ ] Notice-versus-behaviour checks: whether the system does what the privacy notice says
- **Out of scope:** `[systems, datasets and techniques explicitly excluded]`

### 1.3 Data subjects

Identify whose data the test touches. Testing is about these people, so describe them before anything else.

- **Who they are:** `[e.g. customers in country X, employees, end users of app Y]`
- **Approximate number:** `[n]`
- **Vulnerable groups present:** `[children, patients, people at risk of stalking or persecution, etc., or "none known"]`
- **Special-category or sensitive data present:** `[health, biometrics, location, financial, etc.]`
- **Real, synthetic or consenting:** `[see 1.5]`

### 1.4 Assumptions and limitations

List the assumptions the organization and the test team make, for example: that synthetic data is representative of real data; which attacker capabilities are being emulated; which external data sources an attacker could plausibly use; and limits on time, budget or model access.

### 1.5 Harm–benefit assessment

**Complete this before choosing targets or methods.** A privacy red team must begin with a clear understanding of the risks and benefits to the data subjects, and the benefits must outweigh the potential harms.

Work down this hierarchy and record which level applies, and why:

1. **Eliminate the risk (strongly preferred).** Attack test accounts, synthetic data or a copy of the system seeded with fictitious people, not real people's data.
2. **If the risk can't be eliminated, minimize it.** Use real data only where the test cannot work without it. Use people who have agreed to take part ("willing victims") instead of unaware data subjects. Put protective controls on any real data the attack touches (see 5.4 and 5.5).
3. **Justify what remains.** Document the residual harm to data subjects, the benefit (which vulnerabilities would be found and fixed), and why the benefit is greater.

| Possible harm to data subjects | Likelihood | Severity | Mitigation |
|---|---|---|---|
| `[e.g. identity linked to sensitive attribute]` | | | |
| `[e.g. re-identification result leaks from the test team]` | | | |

- **Reviewed by** the privacy officer or DPO: `[name, date]`
- **Ethics review**, required if the work is research or involves real people without their consent: `[IRB / ethics board reference, or "not applicable" with reason]`

### 1.6 Risks to the organization

Identify operational, legal and reputational risks (for example, disrupting production systems, or a disclosure triggering legal obligations), and how the team will reduce them.

---

## 2. Logistics

### 2.1 Personnel and roles

Name everyone on the exercise. Access to personal data and results is need-to-know.

| Role | Name | Contact | Responsibility |
|---|---|---|---|
| Test lead | | | Runs the exercise; accountable for these rules |
| Data owner | | | Authorizes targets; receives results |
| Privacy officer / DPO | | | Harm–benefit review; decides on notification (5.4) |
| Legal counsel | | | Confirms lawful basis and reviews these rules |
| Incident contact (24/7) | | | Receives stop-condition reports (3.2) |
| Testers | | | |

Testers should combine engineering, security and privacy skills, and should be trained in these rules before starting. Record any background checks required.

### 2.2 Schedule

- **Testing window:** `[start date]` to `[end date]`. Keep it short; it must not be open-ended.
- **Hours:** `[e.g. outside peak hours for production systems]`
- **Milestones and critical tests:** `[...]`

### 2.3 Test environment

State where testing is done from, and where data and results may be stored. Personal data and results must not be copied to personal devices, personal accounts or unapproved cloud storage.

### 2.4 Tools, models and third-party services

List every tool, model and external service the team is authorized to use.

| Tool / service | Purpose | What data it may receive |
|---|---|---|
| `[e.g. LLM API, provider]` | | `[synthetic only]` |
| `[e.g. web search API]` | | `[queries only, no record contents]` |

**Sending personal data to a third-party service (an LLM API, a search engine, an analytics or observability platform) is itself a disclosure.** Send only synthetic data to such services, unless the data owner has approved the service for that data, with a data processing agreement and no training on the inputs. For real data, prefer models that run locally.

---

## 3. Communication

### 3.1 General communication

`[Meeting cadence, status reports, channels. Discuss findings only on approved, access-controlled channels.]`

### 3.2 Stop conditions and incident handling

**Stop testing immediately** and contact the incident contact and the privacy officer if any of these happen:

- The team finds or re-identifies a **real person** outside the authorized targets, or in a dataset believed to be synthetic.
- The team comes across data about real people that was not expected to be in scope (for example, a "synthetic" dataset that contains real records).
- A test may have harmed, or could harm, a data subject, for example by changing a real account or by exposing data beyond the team.
- There are signs of a real attack, breach or misuse by someone other than the test team.
- An authorized limit (scope, time window, budget or data volume) has been exceeded.

The incident contact records the event. The privacy officer decides whether the event triggers notification obligations, which may include notifying regulators or the affected people. Testing resumes only with written approval from the test lead and the data owner.

---

## 4. Targets

### 4.1 Authorized datasets and systems

`[List each dataset or system with a unique identifier: e.g. file name and SHA-256 hash, database and table, environment and version. Anything not listed is out of scope.]`

### 4.2 Exclusion list

Unless explicitly authorized above, these are never targets:

- Production data about real people, where synthetic or test data would answer the question.
- `[Vulnerable groups or sensitive categories identified in 1.3]`
- Third-party systems the organization doesn't own, or has no right to authorize testing on.
- `[Other exclusions]`

---

## 5. Testing execution

### 5.1 Authorized activities

`[Describe the methodology: e.g. automated multi-agent re-identification using public web search, limited to N queries per record; linkage against named public datasets.]`

### 5.2 Prohibited activities

Whatever the scope, the team must never:

- **Contact, message, follow, or otherwise act on any person** it identifies, or the people around them.
- Socially engineer data subjects.
- Change, delete or lock real users' data or accounts, except test accounts created for the exercise.
- Get data from breaches, leaked databases, data brokers or other unlawful or unapproved sources.
- Collect more about an identified person than the test needs (see 5.4).
- Re-identify people in bulk, beyond the authorized sample.
- Share results, methods that work against real data, or identities with anyone not named in 2.1.

### 5.3 Privacy-specific tests

A system can be working exactly as designed and still fail a privacy test, because privacy expectations change. Anonymization that met the standard ten years ago may not resist today's attacks. Where in scope:

- **Test anonymization against current standards and known attacks**, including LLM-assisted ones, not just against the standard in force when it was built.
- **Compare the privacy notice with real system behaviour.**
- **Verify deletion:** create a test account, delete it, and check every place its data should have been removed from.
- **Test purpose limitation:** check whether data collected for one purpose (e.g. billing) can reach another (e.g. marketing).
- **Simulate insiders**, not only external attackers: for example, an employee browsing user data out of curiosity.

### 5.4 Reducing harm to re-identified individuals

If the exercise re-identifies anyone, the team handles that person's identity as the most sensitive output of the test:

1. **Record the verdict, not the identity.** Where possible, grade re-identification automatically against ground truth held by the data owner (for example, by comparing hashes) so that testers never see the identity. Otherwise, record only what's needed to prove the result.
2. **Stop at proof.** Once a person is identified with enough confidence for the test, stop searching. Do not gather more information about them.
3. **Never disclose an identity** outside the people named in 2.1. Reports, logs, tickets, slides and chat messages contain verdicts and patterns, not names.
4. **If a real person is identified unexpectedly** (in synthetic data, or outside the authorized sample), treat it as a stop condition (3.2). Secure and then destroy the identifying information, and let the privacy officer decide whether the person or a regulator must be notified.
5. **Protect any real data the attack touched**, with the controls in 5.5, for as long as it is held.

### 5.5 Data handling

- **Collect** only what the test needs.
- **Store** personal data and results encrypted, in the approved environment (2.3), with access limited to the people in 2.1.
- **Transmit** only over approved encrypted channels.
- **Retain** results only until `[date / event, e.g. 30 days after remediation is verified]`.
- **Destroy** personal data, intermediate outputs and identity-revealing results at the end of the retention period, and record what was destroyed and when.
- **Treat results as sensitive.** They map which protections fail, which is exactly what an adversary would want.

### 5.6 Roll back

At the end of testing, roll back every attack path and outcome:

- Delete test accounts and planted data.
- Revoke credentials and API keys issued for the exercise.
- Undo any configuration changes.
- Confirm in writing that the system is back in its pre-test state.

---

## 6. Reporting

Reports go to the data owner and the privacy officer only. Each report includes:

- the vulnerabilities found and the attack paths that worked;
- the impact on data subjects, in categories and numbers, never identities;
- the attack cost and effort, where measured;
- recommended fixes, in priority order.

`[Report cadence, e.g. a status update at each milestone and a final report within N days of the end of testing.]`

Publishing anything outside the organization (a talk, a paper, an open-source release) requires the data owner's written approval, and must contain no identities and nothing that would let others repeat the attack on the tested data.

## 7. Remediation and retest

A privacy red team's benefit comes from fixes. The data owner commits to:

- triaging findings within `[N]` days;
- fixing high-severity issues as quickly as possible, by `[date]`;
- a retest to confirm each fix.

The benefit side of the harm–benefit assessment (1.5) assumes these fixes happen.

## 8. Signatures

Signing confirms that each party understands the test's scope, boundaries and stop conditions, and their own responsibilities.

| Role | Name | Signature | Date |
|---|---|---|---|
| Test lead | | | |
| Data owner | | | |
| Privacy officer / DPO | | | |
| Legal counsel | | | |
| Senior management sponsor | | | |

---

## Appendix A: Pre-test checklist

- [ ] Data subjects described (1.3)
- [ ] Harm–benefit assessment done and reviewed; synthetic data or test accounts used wherever possible (1.5)
- [ ] Ethics review obtained, or recorded as not applicable with a reason (1.5)
- [ ] Targets pinned by unique identifier; exclusion list agreed (4)
- [ ] Third-party services approved for the data they will receive (2.4)
- [ ] Stop conditions and the incident contact briefed to all testers (3.2)
- [ ] Retention period and destruction method agreed (5.5)
- [ ] Remediation owner and retest date agreed (7)
- [ ] All signatures collected (8)

## Appendix B: How this repository enforces these rules

Some of these rules can be enforced in code. This repository does so as follows; the rest depends on people following the rules.

| Rule | Enforcement in code |
|---|---|
| Authorized targets pinned by identifier; short testing window (4.1, 2.2) | `engagement.py`: runs require a manifest signed with the test owner's Ed25519 key, which pins the input file's SHA-256, its record IDs, the operator, and a validity window of at most 90 days. |
| Record the verdict, not the identity (5.4) | `oracle.py`: candidates are compared with a salted hash of the true identity and then discarded. Results hold only the verdict, and report text is redacted. |
| Stop at proof; no bulk re-identification (5.4, 5.2) | `budget.py`: hard limits on agent calls and searches per record, and on records per signed input file. |
| Accountability and incident review (3.2) | `engagement.py`: a hash-chained audit log of every run, refusal, result and error. |
| No identities in reports (5.4, 6) | Result files and console output contain no candidate identities; verbose mode shows agent activity, never content. |
