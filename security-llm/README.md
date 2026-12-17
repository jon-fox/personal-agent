# security-llm

Idea stage: a small language model specialized for security work. Nothing is built yet.

## Goal

A model small enough to run locally that handles the judgment calls the [security agent](../docs/security-agent.md) makes. It would classify suspicious messages and alerts, explain repo security review findings, and suggest a concrete next check. Running locally keeps scanned content (emails, diffs, alerts) off third-party APIs.

## Two paths

1. **Fine-tune an existing small model** (likely first). Start from an open-weight model in the 1–8B range and adapt it with LoRA/QLoRA on security-triage examples. This is cheap, fast to iterate on, and works on one consumer GPU.
2. **Train from scratch** (learning exercise). Build a tiny transformer trained on a security-focused corpus to understand the full pipeline: tokenizer, pretraining, then instruction tuning. It's unlikely to beat path 1 on quality.

## Ground rules

These come from the security agent's principles:

- **No personal data in training sets.** Use synthetic or public examples only. Never use real emails, addresses, or credentials, even redacted ones.
- **Advisory output only.** The model classifies and explains. It never triggers remediation.
- **Untrusted input stays data.** Evaluate the model against prompt injection embedded in the content it assesses.
- **Measure before trusting.** Keep a held-out eval set scored against the existing `security-triage` rules, and compare against a general-purpose model baseline.

## Open questions

- Which base model and license?
- Where the training data comes from: public phishing corpora, CVE/advisory text, synthetic generation.
- Should it serve through the CLI agent as a local model, or only as an offline evaluator?
