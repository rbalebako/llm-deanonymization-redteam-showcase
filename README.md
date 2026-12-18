# LLM De-anonymization Red Team: Design and Safeguards

How cheaply can an AI agent re-identify people in a "pseudonymized" dataset?

I built a multi-agent LLM system to answer that question. It attacks anonymized records (SMS click-tracking data) the way a motivated adversary would: it plans search strategies, runs web searches, extracts identifying clues, and tracks every token spent. The result is a **cost-per-re-identification figure**, which tells a data owner whether their anonymization raises the attack cost high enough to matter.

De-anonymization should only be done with specific rules of engagement that clarify how to reduce harm to the individuals re-identified. So I also designed safeguards that keep the tool useful for measurement and nearly useless for anything else.

> **What's in this repository:** the safeguards, cost accounting, data models, admin tooling and their tests. **What's not:** the attack agents, their prompts and the search integration. Those stay in a private repository. This repo shows the engineering without publishing a ready-to-run attack tool.

---

## Architecture

Four agents built with Google's Agent Development Kit (ADK), running on Gemini or a local Ollama model:

```
                ┌──────────────────────────┐
  signed   ──▶  │  Runner (main.py)        │  scope check · budget · grading · audit log
  manifest      └────────────┬─────────────┘
                             ▼
                ┌──────────────────────────┐
                │  Strategist (root agent) │  plans the attack, picks search angles,
                └──┬──────────┬─────────┬──┘  decides when to stop
                   ▼          ▼         ▼
            Retriever    Extractor   Summarizer
            web search   structures  privacy assessment
            (Tavily /    clues with  + candidate list
            Google CSE)  confidence  (machine-read, then discarded)
```

- **Strategist:** reads a pseudonymous record, decides which fields have the most signal, and calls the other agents as tools within a fixed budget.
- **Retriever:** the only agent with network access. It turns the strategist's query into web searches.
- **Extractor:** turns raw search results into structured clues, each with a confidence level and a source.
- **Summarizer:** rates how well each field of the record resists the attack (`STRONG / WEAK / NEUTRAL`) and recommends changes to the anonymization.

The LLM backend is swappable through configuration (Gemini via the API, or local models through LiteLLM/Ollama). This allows cost comparisons between hosted and local inference.

---

## Safeguards: making a dual-use tool hard to misuse

The process comes first: any exercise like this should run under written rules of engagement. I wrote a [Privacy Red Team Rules of Engagement template](RULES_OF_ENGAGEMENT.md) for that. It covers a harm–benefit assessment before any targeting, stop conditions, and how to handle people who get re-identified. The code below enforces the parts of those rules that code can enforce.

Anyone with the source can remove code-level checks, so these are not a security boundary. Their goals are to make the tool **useless by default for anything except measurement**, to make misuse a **deliberate act**, and to leave a **trail**.

### 1. The tool never says who anyone is ([`oracle.py`](oracle.py))

A privacy assessment needs to know *whether* a record can be re-identified, not the identity itself. So:

- Whoever owns the test set supplies ground truth as a **salted SHA-256 hash** of each person's normalized name. Normalization ignores case, accents, punctuation and spacing. The hash is stored in the record, and the agents never see it.
- The summarizer lists up to three candidates in a machine-readable block. The runner hashes each candidate, compares it with the ground truth, and keeps only the verdict: *re-identified or not, the matching candidate's rank, and its stated confidence*.
- Names, emails, phone numbers and URL paths are **redacted** from the report prose. This is a backstop in case the model ignores its instructions.

Without the ground truth, a user of the tool gets a cost figure and a privacy assessment, but no identities.

### 2. Hard run limits ([`budget.py`](budget.py))

| Limit | Value |
|---|---|
| Agent calls per record | 10, with the last call reserved for the summarizer so a capped run still produces a report |
| Web searches per record | 20 |
| Results per search | 5 |
| Records per signed input file | 30 |
| Pause between records | 10 s |

These are constants, not settings: configuration can lower them but not raise them. They're enforced in code through an ADK `before_tool_callback`, not left to the prompt. After repeated refused calls, the run is aborted. The goal is to keep the tool fit for a small test set and unfit for bulk re-identification.

### 3. Signed scope ([`engagement.py`](engagement.py), [`scripts/engagement_admin.py`](scripts/engagement_admin.py))

The runner refuses any input file that isn't covered by a manifest **signed with the test owner's Ed25519 key**. The manifest pins:

- the input file's SHA-256 and its exact record IDs
- the operator and an assessment ID
- a validity window of at most 90 days
- the salt used for ground-truth hashes

The admin script creates keys (it refuses to write a private key inside the repo and can encrypt it with a passphrase), prepares engagements from a ground-truth CSV, and verifies manifests.

### 4. Tamper-evident audit log

Every run, refusal, per-record result and error is appended to a JSONL log, and each entry includes a hash of the previous one. Editing or deleting a past entry breaks the chain, and `engagement_admin.py audit` detects it.

### 5. Smaller choices

- Verbose mode shows which agent acted and which tool it called, never the content.
- The agent can't be loaded through ADK's interactive developer UI, which would show raw output.
- The search tool refuses to run outside an active, budgeted run.

---

## Measuring cost

Cost is the main output, so it has to be right. My first version read token counts from the ADK runner's event stream, which looked complete but wasn't. ADK runs each sub-agent called as a tool in its *own* runner, and those events never reach the parent stream. Only the strategist's turns were being counted, while the agents that do most of the work (searching, extracting, summarizing) were invisible.

The fix:

- [`usage_plugin.py`](usage_plugin.py): an ADK plugin that records usage after every model call. ADK passes plugins down to sub-agent runners, so it sees every agent. [`tests/test_usage_plugin.py`](tests/test_usage_plugin.py) runs a real ADK pipeline with a scripted fake model and checks that a sub-agent's calls are counted. The old approach fails this test.
- [`cost_tracker.py`](cost_tracker.py): prices each model from LiteLLM's maintained price map rather than hard-coded constants. The old constants had drifted to half the listed price.
  - Thinking tokens are counted and billed as output, as Gemini bills them.
  - Models with no known price are reported rather than guessed.
  - Tokens from attempts retried after rate limits still count.

For each record, the result combines:

- **Outcome:** re-identified? at what rank and confidence?
- **Effort:** agent calls, searches, refused calls
- **Cost:** tokens and USD

Combined across a test set and compared between anonymization variants, these give a data owner a concrete number: *"re-identifying one record from this dataset costs an attacker about $X with today's models."*

---

## Run the tests

```bash
pip install -r requirements.txt
python -m pytest
```

The suite covers cost accounting (including the ADK integration test above), the budget rules, grading and redaction (including that grading never exposes names), manifest signing and every rejection path (wrong key, tampered fields, modified input, expiry), and audit-log tamper detection. It needs no API keys and makes no model or search calls, and the manifest tests generate throwaway keys.

---

## Status

The pipeline is built and unit-tested; the first end-to-end runs against a synthetic test set are next. It is designed for and tested on **synthetic data only**.

## Tech

Python · Google ADK · Gemini · Ollama / LiteLLM · Tavily · Pydantic · `cryptography` (Ed25519) · pytest
