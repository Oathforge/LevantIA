# Human decisions

Every question to the user, selection, approval or review follows this rule. All
text addressed to the user is in the language they are writing in, labels included
(**RECOMENDADA** / **RECOMMENDED**, **Tu respuesta** / **Your answer**). What
`survey.py` stores (question, proposals, statement, reason) is in the run language.

## When to ask

Assume what the sources support and ask about what they do not:

- **Assume without asking** what the sources state (`declared`) or what follows from
  them (`derived`, marked `(deducido)` / `(derived)`, by run language). It is shown in the next review.
- **Ask** about every uncertainty that changes how the system behaves for the
  business: an assumption that is not clear (`hypothesis` claims), an uncertainty the
  source itself states (`question` claims) and contradictions between sources. Also
  ask about the source set and the process map.
- **Keep as an open question without asking** (`survey.py defer`, with the reason)
  only what does not change the survey: an uncertainty about a detail that alters no
  step, rule, actor or process. Never defer to avoid a question that matters.

Keep the number of questions proportionate:

- Ask after the process map is approved, never during extraction.
- One question per matter: group the uncertain claims that one answer settles
  (`survey.py decisions` lists them by process and subject). A matter is asked once.
- Do not ask about what the sources resolve unambiguously.
- `survey.py check` refuses a survey that still has uncertainties without a decision,
  so none is lost silently.

## How to present a decision

One decision per turn. First, a normal message with the context in functional
language: the problem, what the sources say (and what they do not), the uncertainty,
the impact and the affected processes. Then the numbered options:

1 and 2. **Two solutions proposed by the LLM**, concrete, distinct and viable, each
   with outcome, rationale, consequences and risks. Exactly one is labelled
   **RECOMENDADA**, with the reason.
3. **Tu respuesta**: the user writes their own solution. Apply it as written, without
   a second confirmation round. Ask again only if it is ambiguous or contradicts the
   sources.
4. Only for uncertainties about behaviour (never for the process map or the source
   selection): **registrar como pregunta abierta**, keeping the matter as a `PA-nnn`
   with the hypothesis of the recommended option. It is never the recommended option.

Record every answer about an uncertainty with `survey.py decide` (the question, both
proposals, the recommended one, the option chosen and the literal answer). Options 1
to 3 add a `confirmed` claim with the resulting statement: the survey cites it with
the mark `(confirmado)` / `(confirmed)` and the uncertain claims it settles can no longer be cited.
Option 4 keeps the uncertain claims, which must then be cited in an open question.

When the sources do not settle the matter, both solutions are declared assumptions:
say so, and never present them as observed facts.

If the platform offers a selector that can show the context, use it to collect the
answer after the message, never instead of it. Otherwise wait for a number or free
text in the conversation. If the user says they cannot see the proposal, show it
again in the conversation.

## What counts as an answer

- A question, "tell me more" / "explica más", "ok" or "vale" after an explanation is
  not approval.
- A bare "3" without text is not a solution: ask for the text.
- Record the literal answer before acting on it (`survey.py approve-map` for the
  process map, `survey.py decide` for an uncertainty).
- Choosing an option resolves that decision only. It does not approve later steps.
