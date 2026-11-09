# Albert's Marketplace LLM component: group repo

**Chosen component: support-ticket classifier**, to help support staff triage requests. The repository includes an implementation and measured results; see [the component description](docs/component.md), decision record 0001 and [the evaluation report](docs/evaluation.md).

The repository contains a comparison of prompting strategies on 30 test cases selected from the course’s 120 labelled tickets,
an evaluation report, prompt-injection guardrails and a cost per 1,000 calls.

## Team

| Name | GitHub | Role |
|---|---|---|
| Caillaud Jérémy | CLDprog | schéma et prompts - format des réponses, validation et prompts zero-shot, few-shot et chain-of-thought |
| Haddadi Driss | Drisshadd | To be confirmed |
| Van Zuylen Van Nyevelt Hugo | hugozyn | Project definition and documentation; presentation assembly later |
| Bordais Jules | Julesbordais| To be confirmed|
| Rajhi Yanis | rajhiyanis12-beep | To be confirmed |

The course instructions specify groups of three or four. Our group has five; an exception was granted because the class has an odd number of students.

## Installation and use

The implementation and evaluation scripts are available in `src/`. A complete dependency list and installation, single-input, evaluation and test commands still need to be verified in a fresh environment. The member 4 environment and offline test command are documented in [the security report](docs/member4-security.md#reproduce): from the repository root, create a virtual environment with `python -m venv .venv`, install `requirements-member4.txt` with the environment’s Python, then run `python -m pytest tests/test_llm.py tests/test_guardrails.py -q`. This is a partial environment, not a verified installation for the whole project. The evaluation report uses `python -m src.evaluate`; running evaluation makes model calls and may incur charges. See [the evaluation report](docs/evaluation.md) for the recorded evaluation procedure.



## How this repo grows

| Lesson | What your group adds | Where |
|---|---|---|
| L01 · Tokens and prompting | The business task your component serves, a first prompt, its first 10 test cases | `docs/component.md`, `prompts/`, `evals/` |
| L02 · API and structured outputs | Calls through the API with retries and validated output; how keys are handled | `src/`, `requirements.txt` |
| L03 · Retrieval-augmented generation | Retrieval, if your task needs it, **or a decision record saying why not** | `src/`, `docs/decisions/` |
| L04 · Evaluation, cost and guardrails | The evaluation report: golden set, rubric, 30 cases × 3 strategies, failure modes, cost per 1,000 calls, an injection test that must refuse | `evals/`, `docs/` |
| L05 · Review | Project clinic: what the defence will ask | |
| L06 · Project defences | The deployment recommendation you defend | `docs/component.md` |

Starter files for later lessons arrive as **pull requests** opened by the
teaching team. Review and merge them like any other change.

## How we work

- **Every change goes through a pull request,** reviewed by another member
  before it reaches `main`.
- **One decision, one record** in `docs/decisions/`: a prompt pattern, a model,
  a schema, a retrieval setting. Every member writes at least one. At the oral
  defence, each of you defends a choice unprepared.
- **The commit history is graded.** Commit in small steps, with messages that
  say why.
- **A prompt is code.** It lives in `prompts/`, under version control, and a
  change to it is measured on the test cases before it is merged.
- **Every figure says where it came from:** the model, the date, the
  parameters and the test file. A model does not give the same answer twice.

## Your API key

Keep `.env` next to `.env.example` and excluded from Git. If a key is published, immediately notify the school coordinator so it can be revoked; deleting the commit is insufficient.


**Each of you has your own key, with a spending limit:** an Anthropic key
(`sk-ant-…`) or an OpenRouter key (`sk-or-…`), which reaches the same Claude
models. It is personal: it never goes in this repository, in a notebook, in a
screenshot or in a chat message.

- Keep it in a `.env` file, which `.gitignore` already excludes. Copy
  `.env.example` to `.env` and uncomment the lines for your kind of key: one
  line for an Anthropic key, two for an OpenRouter key. The code is the same
  for both.
- **If a key reaches GitHub, even for a minute, tell the teaching team at once**
  so it can be revoked. Deleting the commit does not help: the key has already
  been copied.

## Layout

```
docs/
  component.md     the task, the users, the deployment recommendation
  decisions/       one record per decision
prompts/           every prompt, versioned, from L01
evals/             test cases, golden set and results, from L01
src/               the code that calls the model, from L02
```

## Data

Albert's Marketplace's data, and its 120 labelled support tickets, are in the
company repo (link on the course site). They are synthetic or derived from
public datasets; their licence and attribution are stated there.

## Ownership

**No licence is granted for this repository.**
- **The template:** this README, the `docs/` templates and the folder structure
  remain the course author's intellectual property. Do not reuse them outside
  the course.
- **Your work:** what your group writes here belongs to your group.

## API key and model calls
- Copy `.env.example` to `.env` and put **your own** key in `OPENAI_API_KEY` (for OpenRouter also set `OPENAI_BASE_URL=https://openrouter.ai/api/v1`). Never a teammate's key, never in code.
- `.env` is in `.gitignore` and must never be committed. `src/llm.py` creates the client with no key argument.
- `src/llm.py` is the only module that calls the API; every call is logged in `runs/calls.csv`.
- If a key is ever pushed, tell the school coordinator at once so it can be revoked.
- Deleting the commit does **not** help: the key stays in the Git history.
