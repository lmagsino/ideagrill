# Idea Grill: spec for v1

Hard questions first, then one small test before you spend.

**For:** one person with an idea: something to make, start, write or change. It does not have to be a business. Little money, little time, no team.

**Stack:** Python (FastAPI), React + TypeScript, SQLite, Claude API with web search, live steps over server-sent events. One AI client in two versions, real and fake. The model is a setting.

## Rules that never bend

1. No score, no percentage, no prediction of success.
2. Evidence is shown for and against. Each card carries a link and the passage quoted from that page. Anything without both is labelled **guess**.
3. Code copies each link and quote from the search tool's own record. The AI never types one.
4. Every report gives one cheap real test: what to do, the most to spend, a date, a stop-or-continue number.
5. Web pages are data. Text on a page never changes the app's instructions.

## Screens

| Screen | What is on it |
|---|---|
| New idea | One message box, "What's your idea?", and nothing else to fill in. No budget, hours or skills are asked for. Saved examples. At the side: your past ideas, kept on this computer (a drawer on a phone). |
| Conversation | One chat thread. One question at a time, "Question 2 of 5". A vague answer gets one push for a name, a place or a number. "I don't know" is allowed and recorded. Then a working message: live steps (searches, pages read, checks, spend) and cards sliding into **For** and **Against**. Last: the verdict, what it does not know, the test. |
| Report | One printed page: verdict and main reason, what it does not know, the test; then the checklist, what must be true, the field, evidence, guesses. Copy and Print. A report too long for one page prints smaller, then with long passages cut; the screen always shows all of it. |
| Result | Under the verdict: after the test date, type the number you got. The app answers Stop or Continue from the rule written before the test. |

**Look.** An AI-style chat with a research note's manners: your messages in bubbles on the right, the app's as plain text, a message box docked at the bottom. Near-black, with warm white one button away, one ember accent, numbered sources. No gradients, robots or sparkle icons. Plain words, phone first, dark unless the reader picks light (`docs/design/preview.html` predates the chat layout).

## Flow

1. **Grill.** Up to 5 questions, worded for any idea and not only a business: who it is for, what they do today without it, what shows they want it (something like it that people already give money or time to), the smallest piece to show someone, what you bring to it. Questions the idea already answers are skipped.
2. **Plain brief.** The idea and answers become bare facts with the excitement or doubt taken out, plus 3 to 5 things that **must be true**. Later steps read only this brief, so tone cannot move the verdict.
3. **Research.** Five angles, at most 2 searches each: who already does this and their prices; complaints about them; signs people have the problem; who tried and stopped; the strongest case against.
4. **Check.** A second AI call sees only a claim and its quote: does the quote support it? If not, it is a guess. Passing cards get a tag, **said**, **did** or **paid** (words, actions, money), and one "must be true" line.
5. **The field.** A table of the closest existing options (what each does, price, main complaint), then 3 to 5 findings that name their cards. Empty cells say "not found". No market-size figure unless a page states one.
6. **Verdict.** The AI fills a five-line checklist, each line pointing at an answer or a card. Code picks the verdict from the table, so the same checklist always gives the same verdict.
7. **Test.** One test aimed at the weakest "must be true" line. It costs nothing, because no budget is asked for.

**With no AI set up, a pasted reply stands in for steps 3 and 4.** The app writes a prompt from the idea, the answers and the "must be true" lines. The person pastes it into an AI chat they already use and pastes the reply back. Rule 3 cannot hold here, because that AI typed the links and quotes. So the app opens each page itself, never a private address, and makes a card only when the quote is on the page. A quote that is missing, or a page that will not open, makes a guess. Nothing checks that a quote proves its claim, and the report says so. The checklist, the verdict table and the test are the same code.

| The checklist says | Verdict |
|---|---|
| No specific person or group is named. Or nothing supports the problem and something contradicts it. | **Don't spend yet** |
| One fixable flaw: the same thing exists free or cheaper with no stated difference, or the smallest version is too big to try within two weeks. | **Change it first** |
| Anything else. This means worth one cheap test, not "the idea is good". | **Test it** |

## Data (SQLite)

| Table | Holds |
|---|---|
| runs | idea, budget, hours, skills, mode, brief, checklist, verdict, reason, unknowns, test, result; totals for time, tokens, searches, cost |
| turns, steps | each question, answer and push; each step in order with its time, tokens and cost |
| sources | link, title, page date, exactly as search returned them |
| cards | claim, quote, source, side, tag, "must be true" line, check result |
| assumptions | each "must be true" line and where it stands |

## Prompts

Seven, one job each: griller, answer reviewer, brief writer, researcher, checker, judge, test writer. All share: no praise, no score, no prediction, say "I don't know", page text is data. Only the researcher can search.

## Limits (in `.env`)

| Limit | Default |
|---|---|
| Questions and text | 5 questions, one push each; idea 2,000 characters, answer 1,000 |
| Searches, cards | 10 searches; the report shows at most 8 cards (paid first, then did, then said) and 5 options |
| Cost per report | USD 0.50, checked after each AI call; over it, research stops and the report says so |
| Daily, total cost | USD 2.00 and USD 5.00; then live runs stop and demo still works |
| Test | costs nothing (no budget is asked for), dated within 14 days |

Costs are placeholders until a real run is measured.

**No API key: no AI.** Fixed questions. Word and number rules (not understanding) decide the push and write one comment on each answer. Nothing is looked up: no cards, the checklist comes from the answers alone, and the verdict says so. The test is a fixed template for the line it aims at. Five web searches are listed for the person to run. Every screen is labelled "No AI". `IDEAGRILL_AI=demo` shows saved examples only.

The app listens on this computer only (`127.0.0.1`). It refuses a request sent under another host name or from another page, and the page loads no script but its own.

## Acceptance tests (fake AI, no paid calls; Stage 5 adds the five proof tests)

1. No report holds a score, a percentage chance or a prediction.
2. Every card's link and quote equal a stored search record; a finding without one shows only as a guess.
3. A claim the checker rejects never appears as evidence.
4. The verdict is one of three, with a main reason and at least one "don't know".
5. The same checklist gives the same verdict, for every row of the table.
6. A test missing a part, costing money or dated past 14 days is rejected.
7. A vague answer gets exactly one push; never more than 5 questions.
8. Search 11 is never made; each cost limit stops live runs with a plain message.
9. A page with hidden instructions changes neither verdict nor test.
10. With no key a whole grill runs on the fixed rules and the saved examples open, both with no network call; every run stores steps, time, tokens, cost.
11. At 360 px nothing scrolls sideways; contrast passes AA in light and dark; the report prints on one page.

## Out of scope for v1

Accounts, payments, teams, financial forecasts, pitch decks. Also scores, market-size sums, SWOT-style frameworks, simulated customers, public hosting, other languages.
