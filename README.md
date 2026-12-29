# Idea Grill

Hard questions first, then one small test before you spend.

Idea Grill is a web app for one person with an idea: something to make, start, write or change.
It does not have to be a business. It looks and works like a chat. You type the idea and nothing
else: no budget, no form. It asks up to five hard questions, looks on the web for evidence on
both sides, and ends with one small real-world test that costs nothing: what to do, a date, and a
number that means stop or continue.

It never gives a score and it never predicts success.

## Status

Version 1 is built and runs on your own computer.

- **With no API key it uses no AI at all.** The five questions are fixed. Fixed rules decide when
  an answer is too wide and write one plain comment on each answer. Nothing is looked up, so the
  verdict rests on your answers only, and the report says so. It still ends with one small test,
  and it gives you five web searches to run yourself. The rules match words. They do not
  understand your idea.
- **With no key you can still bring an AI's findings in by hand.** Under the verdict the app
  writes a prompt for an AI chat you already use, one that can search the web. You paste the
  prompt there and paste the reply back. The app opens each page the reply names and keeps a
  quote only when it finds those words on the page. Everything else is listed as a guess. The
  app calls no AI and spends nothing. It checks that a quote is on its page. It cannot check that
  the quote proves its claim, and a page that refuses the app is listed as not checked. This has
  been tried once, with a reply written by hand: no real AI chat's reply has been through it yet.
- **The AI part** (web research, evidence cards, a verdict from that evidence) has only ever run
  with saved examples and a scripted stand-in. No real AI call has been made yet, so nothing here
  shows how good the real answers are.
- **What has been tested, and what failed,** is in [docs/PROOF.md](docs/PROOF.md): five tests
  that try to make it go wrong, with the expected results written before the run. Short version:
  with no AI, do not trust the verdict. It says "Test it" for four of five bad ideas when the
  answers are exact. The real AI has not been through these tests yet.

- The spec: [`docs/SPEC.md`](docs/SPEC.md)
- A still preview of the look: [`docs/design/preview.html`](docs/design/preview.html)

## Run it

You need Python 3.12 or newer and Node 22 or newer.

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt

cd ../frontend
npm install
npm run build

cd ../backend
.venv/bin/python -m ideagrill
```

Then open <http://127.0.0.1:8787>. The app answers only on this computer.

## Five ways it runs

| Mode | How | What it does |
|---|---|---|
| No AI | No key set. This is the default. | Fixed questions, rule-based pushes and comments, a rule-written test, five searches to run yourself. Nothing leaves your computer. No cost. |
| No AI, with a pasted reply | In the no-AI mode, use the block under the verdict. | You carry a prompt to an AI chat you already use and paste its reply back. The app opens the pages the reply names, from your computer, and keeps only the quotes it finds there. No key. No cost. |
| Live | Copy `.env.example` to `.env` and put your Anthropic API key in it | Real questions and real web searches. This costs money. The limits are in `.env`. |
| Examples only | Start with `IDEAGRILL_AI=demo` | Opens three saved example reports. Nothing can be started. |
| Scripted | Start with `IDEAGRILL_AI=fake` | Runs the whole flow on your own idea with scripted answers. Nothing is researched. For trying the app and for tests. |

With a key in `.env`, `IDEAGRILL_AI=rules` still gives the no-AI mode.

The three examples were built by hand from real web pages, and each one says so. To check that every
quote in them is still on its page: `backend/.venv/bin/python backend/tools/check_quotes.py`.

## Tests

```bash
cd backend && .venv/bin/python -m pytest -q
cd frontend && npm test
```

Neither needs a key or makes an AI call.

## Built with AI

An AI coding assistant (Claude Code) helped research, design and write this project.

## Credits

The style of the questions draws on ideas from `/office-hours` in
[gstack](https://github.com/garrytan/gstack) (MIT). No text was copied from it.
