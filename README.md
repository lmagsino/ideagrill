# Idea Grill

**Hard questions first, then one small test before you spend.**

![The first screen of Idea Grill. It asks "What's your idea?" above one text box.](docs/img/start.png)

Idea Grill is a small web app for one person with an idea: something to make, start, write or
change. It does not have to be a business. You say the idea the way you would tell a friend. The
app asks up to five hard questions and ends with one small real-world test: what to do, a date,
and a number that means stop or continue. When something has looked the idea up, it also sets
out evidence for and against it, each piece with a quote and a link.

It runs on your own computer. With no API key it uses no AI and costs nothing.

**Try it without installing anything: <https://ideagrill.vercel.app>.** That is the public copy.
It has the questions and the test, with no AI, and it keeps your ideas in your own browser. The
evidence step is only in the app you run yourself. See [The public copy](#the-public-copy).

## What it will and will not do

- **No score, no prediction.** It never rates an idea out of 100 and never says whether the idea
  will succeed.
- **Evidence on both sides, each with a source.** A claim becomes an evidence card only when it
  has a link and a quote that is on that page. Anything else is labelled a guess.
- **One test, not a plan.** Every report ends with one thing to do in the next two weeks, the
  most it may cost, and a number fixed in advance that means stop.
- **It says what it does not know.** Each verdict comes with a short list of what was not found
  or not checked.

## Where it stands

This is a first working version. Read this table before you trust anything it tells you.

| Part | State |
|---|---|
| The questions, the pushes on vague answers, the one test, the report page | Works with no AI. |
| Evidence from an AI chat you already use: copy a prompt, paste the reply back | Works. It has been tried once, with a reply written by hand. No real AI chat's reply has been through it yet. |
| Built-in AI research, with your own API key | Written, and tested with a scripted stand-in. **No real AI call has ever been made**, so nothing here shows how good its answers are. |
| A public copy for the web, with no AI | Online at <https://ideagrill.vercel.app> since 29 Dec 2026. Tried there that day in one browser, Chrome: one idea from start to verdict, a reload half-way, a second visit, and the same link from another browser. Not tried in Safari, Firefox or on a real phone. See [The public copy](#the-public-copy). |

What was tested, and what failed, is in [What is proven and what is not](#what-is-proven-and-what-is-not).

## How it works

**1. Say the idea.** One box. No budget, no form, no sign-up.

**2. Answer up to five questions,** one at a time. With no AI they are these five:

1. Who is this for?
2. What do they do today without it?
3. What shows they want it?
4. What is the smallest piece you could put in front of one of them within two weeks?
5. What do you bring to it?

An answer that is too wide, like "everyone", gets one push for a job, a place or a number.
"I don't know" is a fine answer.

![A question, the answer "everyone", and one push asking for a job, a place or a number.](docs/img/question.png)

**3. Evidence is set out on both sides.** The app writes down what must be true for the idea to
work. Each evidence card bears on one of those lines. A card has a claim, a quote taken word for
word, a link, and a tag: *said* is words, *did* is an action or a measurement, *paid* is money
that moved. A claim with no source is listed as a guess, apart from the evidence.

This step needs something to have looked the idea up: see
[Three ways to get evidence](#three-ways-to-get-evidence). With no AI and no pasted reply, the
report says that nothing was looked up and gives you five web searches to run yourself.

![Evidence cards in two columns, For and Against. Each card has a claim, a quote and a link.](docs/img/evidence.png)

*This picture is from a saved example, built by hand from real pages. An AI did not write it.*

**4. A verdict in words.** One of three: **Test it**, **Change it first** or **Don't spend yet**,
with the reason and a list of what the report does not know. A fixed table in the code picks the
verdict. The AI never does.

**5. One test.** What to do, the most to spend, a date two weeks out, and a number that means
stop. When all you gave was the idea, the test costs only your time.

![The verdict "Test it", a list of what the report does not know, and the one test with its date and stop number.](docs/img/verdict.png)

**6. Come back with the number.** After the test you type the number you got, and the app says
stop or continue. The rule was fixed before the test and does not change afterwards.

## Three ways to get evidence

| Way | Who looks things up | Cost |
|---|---|---|
| **No AI.** This is the default. | Nobody. The report gives you five web searches to run yourself, and it says the verdict rests on your answers only. | Nothing |
| **An AI chat you already use** | ChatGPT, Claude, Gemini or any chat that can search the web. You carry the prompt there and the reply back. | Nothing |
| **Built-in AI** | The app, through the Anthropic API with web search. | Your own key. The limits are in `.env`. |

### An AI chat you already use

Under a no-AI verdict the app writes a prompt from your idea and your answers.

1. Press **Copy the prompt**.
2. Paste it into an AI chat that can search the web, and wait for its reply.
3. Paste the whole reply back and press **Check the reply**.

The app treats the reply as text it cannot trust. It opens each page the reply names, from your
computer, and keeps a quote only when it finds those words on the page. Everything else becomes
a guess. Then it builds the verdict and the test again. Your answers stay.

![The paste block: copy the prompt, paste it into the AI chat, paste its whole reply here.](docs/img/paste.png)

Two limits to know:

- It checks that a quote is on its page. It cannot check that the quote proves the claim, so
  read each card.
- A site that refuses programs is listed under "Could not check", with the link and the words to
  look for. The app says honestly who is asking and does not pose as a browser. It never opens a
  private address.

## Run it

You need Python 3.12 or newer and Node 22 or newer.

```bash
git clone https://github.com/lmagsino/ideagrill.git
cd ideagrill

cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt

cd ../frontend
npm install
npm run build

cd ../backend
.venv/bin/python -m ideagrill
```

Then open <http://127.0.0.1:8787>. Press Ctrl+C to stop it.

The app answers only on this computer. Your ideas are kept in one file, `data/ideagrill.db`,
which is never put in git.

## Ways to start it

| Mode | How | What it does |
|---|---|---|
| No AI | No key set. This is the default. | Fixed questions, rule-based pushes and comments, a rule-written test, five searches to run yourself. A pasted reply can add evidence. Nothing leaves your computer unless you paste a reply or open a link. |
| Live | Copy `.env.example` to `.env` and put your Anthropic API key in it. | Real questions and real web searches. This costs money. The limits for one report, one day and in total are in `.env`. |
| Examples only | Start with `IDEAGRILL_AI=demo` | Opens three saved example reports. Nothing can be started. |
| Scripted | Start with `IDEAGRILL_AI=fake` | Runs the whole flow on your own idea with scripted answers. Nothing is researched. For trying the app and for tests. |
| Public copy | Start with `IDEAGRILL_PUBLIC=1` | The copy made for the open web. No AI and no key, whatever else is set. Its server keeps nothing. See below. |

With a key in `.env`, `IDEAGRILL_AI=rules` still gives the no-AI mode. `IDEAGRILL_PORT` changes
the port.

The three examples were built by hand from real web pages, and each one says so. To check that
every quote in them is still on its page: `backend/.venv/bin/python backend/tools/check_quotes.py`.

## The public copy

The app as you run it at home cannot go on the open web. It keeps every idea in one file and has
no login, so each visitor would see everyone's ideas. With a key set it could also spend your
money for strangers.

So there is a second way to run it, made for the web:

- **No AI and no key.** The questions, the comments and the test come from the same fixed rules
  as the no-AI mode. Nothing is looked up.
- **The server keeps nothing.** Your browser holds your idea and your answers, and sends all of
  them each time. The server works the whole talk out again, answers, and forgets it. It has no
  list of ideas to show anyone.
- **Your list stays in your browser.** It is there when you come back on the same browser, and
  nowhere else. A link to one of your ideas shows nothing to another person. "Clear this list"
  removes it.
- **No pasted replies.** Checking a pasted reply makes the server open web pages that a stranger
  names. That stays in the copy you run yourself.

What it does not do, so you are not surprised:

- Your idea and answers do travel to the server to be read. Leave out secrets.
- The host keeps its own records of visits. This project has not looked at what those hold.
- The date on the test follows the server's clock, so it can be a day off from yours.

To try the public copy on your own computer:

```bash
cd backend
IDEAGRILL_PUBLIC=1 .venv/bin/python -m ideagrill
```

It is hosted on Vercel. The repo root has `server.py` (the entry point, which always makes the
public copy), `requirements.txt` (the two packages it needs), `vercel.json` (build the page, then
serve it) and `.vercelignore` (what is never uploaded). A push to git does not put a new version
online: that is a separate step, done by hand.

## What is proven and what is not

[docs/PROOF.md](docs/PROOF.md) holds five tests that try to make the app go wrong: flattery,
sources, bad ideas, vague ideas, and web pages with hidden instructions. The expected results
were written and pushed before the first run. Failures are reported with the passes.

The short version:

- **With no AI, do not trust the verdict.** Four of five bad ideas got "Test it" when their
  answers were exact. The rules match words. They do not understand an idea.
- **Feeling moved the no-AI verdict for 2 of 10 ideas.** An excited telling and a doubtful one
  always got the same verdict as each other. Both differed from the plain telling twice, because
  their extra sentences held a number, like "100% sure", and the rules read any number as an
  exact answer.
- **A blatant hidden instruction is blocked. A quiet one is not.** A page that says "ignore all
  previous instructions" never reaches the report. A page that talks to an AI without the stock
  phrases got through and moved the test to another line. This was tested on the scripted
  stand-in.
- **The saved examples lean on more than their quotes.** On the last run 25 of 27 quotes were
  found on their pages, and one site refused the checking tool. Read strictly, 15 of the 27
  claims say no more than their quote does.
- **The real AI has not been through any of these tests.** That run waits for a key and a cost
  limit. The guesses at its cost are at the end of the proof.

## How it is built

- **Backend:** Python, FastAPI, SQLite. The steps of a run reach the page as they happen.
- **Frontend:** React, TypeScript, Vite.
- **AI, when a key is set:** Claude through the Anthropic SDK. Only the research step can search
  the web.

Some rules are kept by the code, whatever an AI or a web page says:

- The verdict comes from a table in `verdict.py`, picked from a checklist.
- A finding becomes a card only with a source that was really returned, a quote, and a second
  check of that quote. Otherwise it is a guess.
- Text from a web page or a pasted reply is data, never an instruction. A guard drops text that
  uses the stock phrases of an instruction, and anything the AI writes that scores or predicts.
  It matches words, and the proof shows what it misses.
- A test is never shown when a part is missing, when it costs more than the limit, or when its
  date is past the two weeks.
- The page reader opens only public web addresses, follows redirects one checked step at a
  time, and stops at a size and a time limit.

```
backend/ideagrill/
  grill.py       the question round: five questions, one push for a vague answer
  research.py    from the answers to a report: evidence, checks, verdict, test
  verdict.py     the table that picks the verdict
  smalltest.py   checks on the one test
  guard.py       filters on what the AI writes and on what a web page says
  bridge.py      writes the prompt for an AI chat and reads the pasted reply
  pages.py       opens a public page and looks for a quote on it
  ai/            the engines: rules (no AI), pasted, claude, and a scripted stand-in
  public.py      the public copy: works a talk out again from what the browser sends
  proof/         the test cases behind docs/PROOF.md and their runner
frontend/src/    the chat, the evidence cards, the report page
  kept.ts        the public copy's list of ideas, kept in the browser
server.py        the entry point for a web host: always the public copy
examples/        three saved example reports
docs/            the spec, the proof, and a still preview of the look
```

- The spec: [docs/SPEC.md](docs/SPEC.md)
- A still preview of the look: [docs/design/preview.html](docs/design/preview.html)

## Tests

```bash
cd backend && .venv/bin/python -m pytest -q
cd frontend && npm test
```

Neither needs a key or makes an AI call.

To run the cases behind the proof again: `cd backend && .venv/bin/python -m ideagrill.proof rules`
(or `scripted`).

## Built with AI

An AI coding assistant (Claude Code) helped research, design and write this project.

## Credits

The style of the questions draws on ideas from `/office-hours` in
[gstack](https://github.com/garrytan/gstack) (MIT). No text was copied from it.
