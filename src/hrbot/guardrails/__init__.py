"""Application-layer guardrails (plan.md § Guardrails, D-009, D-020).

- `injection`: versioned prompt-injection rules for questions, passages and stored turns.
- `domain`: the HR-topic gate (keyword list plus similarity to the corpus centroid).
- `pii`: redaction applied wherever text is logged, traced or kept in memory.

The platform layer (the content filter of the chat deployment) is mapped by the Azure provider.
"""
