# Idea Grill

Hard questions first, then one small test before you spend.

Idea Grill is a web app for one person with an idea or a project, little money and no team.
You type the idea. It asks up to five hard questions, looks on the web for evidence on both sides,
and ends with one cheap real-world test: what to do, the most to spend, a date, and a number that
means stop or continue.

It never gives a score and it never predicts success.

## Status

Version 1 is built and runs on your own computer. It has only ever run with saved examples and a
scripted stand-in for the AI. No real AI call has been made yet, so nothing here shows how good the
real answers are. That is the next stage.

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

## Three ways it runs

| Mode | How | What it does |
|---|---|---|
| Examples only | No key set. This is the default. | Opens three saved example reports. No AI call, no cost. |
| Scripted | Start with `IDEAGRILL_AI=fake` | Runs the whole flow on your own idea with scripted answers. Nothing is researched. For trying the app and for tests. |
| Live | Copy `.env.example` to `.env` and put your Anthropic API key in it | Real questions and real web searches. This costs money. The limits are in `.env`. |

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
