# NEXLEVR - Content Desk: Multi-Step Content Agent

Content Desk is a local web application in which four agents (Planner, Researcher, Writer, and Reviewer) work in sequence to produce a weekly content pack for a brand. It is written in Python and runs on a local model through Ollama (`qwen3.5:2b`).

Each content pack contains:

- One blog draft
- Three social media posts
- One email newsletter

Every tool call is logged, and the Reviewer flags factual claims that are not backed by a source.

## Demo Video

https://github.com/user-attachments/assets/5831c261-16be-4cb6-b285-4d7b381628d3

## Features

- Four-stage agent pipeline with live progress in the browser
- Research from a brand fact file and Wikipedia, with numbered citations such as `[S1]`
- Rule-based claim checker, supported by a second review from the language model
- Automatic revision loop for unsupported claims
- Test option that plants a fake claim to demonstrate the Reviewer
- Full tool call log, viewable in the browser and saved as JSON Lines
- Markdown export of the finished content pack
- No third-party Python packages

## How It Works

```mermaid
flowchart LR
    A[Topic] --> B[Planner]
    B --> C[Researcher]
    C --> D[Writer]
    D --> E[Reviewer]
    E -- unsupported claims --> D
    E --> F[Content pack and logs]
```

| Agent | Responsibility | Tools |
|---|---|---|
| Planner | Chooses the angle, blog title, and search terms | `llm_generate` |
| Researcher | Collects and numbers the sources | `load_brand_facts`, `wikipedia_search` |
| Writer | Writes and revises the content | `llm_generate`, `llm_revise` |
| Reviewer | Checks claims against the sources | `check_citations`, `llm_fact_review`, `remove_unsupported` |

The order of the agents is fixed in code. This keeps the workflow predictable with a small local model.

## Reviewer Rules

The rule-based checker flags a sentence when:

1. It looks like a factual claim (for example, it contains a number or a health-related word) but has no citation.
2. It cites a source that does not exist.
3. It contains a number that does not appear in the cited source.
4. It shares too few words with the cited source.

Flagged sentences are sent back to the Writer for up to two revision rounds. Sentences that still fail the rule-based check are removed. Findings from the language model review are sent to the Writer but never cause removal on their own.

## Requirements

- Python 3.9 or later
- [Ollama](https://ollama.com)
- Internet connection (for Wikipedia research)

## Installation and Usage

1. Clone the repository.

   ```bash
   git clone https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
   cd YOUR_REPOSITORY
   ```

2. Download the model.

   ```bash
   ollama pull qwen3.5:2b
   ```

3. Start the server.

   ```bash
   python server.py
   ```

4. Open `http://127.0.0.1:8000` in your browser.

5. Enter a topic and select **Create content pack**.

To run the pipeline from the command line instead:

```bash
python agent.py "jasmine tea"
```

## Output

Each run creates a folder in `runs/<run-id>/`:

| File | Content |
|---|---|
| `tool_calls.jsonl` | One record per tool call: agent, tool, arguments, result, status, and duration |
| `content_pack.md` | Blog draft, social posts, newsletter, sources, and reviewer catches |

Long tool results are shortened in the log. The `content_pack.md` file is written only when a run finishes successfully.

## Configuration

| Setting | Default | Description |
|---|---|---|
| `brand.json` | Lumen Leaf Tea | Brand name, audience, voice, and facts |
| `OLLAMA_MODEL` | `qwen3.5:2b` | Environment variable for the model name |
| `OLLAMA_HOST_URL` | `http://127.0.0.1:11434` | Environment variable for the Ollama address |

Lumen Leaf Tea is a fictional brand created for this demonstration.

## Project Structure

```text
.
├── agent.py          Agents, tools, claim checker, and logging
├── server.py         Local web server and API
├── brand.json        Brand profile and facts
├── test_agent.py     Offline tests
├── static/
│   ├── index.html    Page layout
│   ├── style.css     Styling
│   └── app.js        Browser logic
└── README.md
```

## API

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Checks whether Ollama and the model are available |
| `POST` | `/api/run` | Starts a run with `{"topic": "...", "audit": true}` |
| `GET` | `/api/run/<id>` | Returns the progress and results of a run |

## Testing

```bash
python -m unittest -v
```

The tests use a simulated model and simulated research results, so they do not require Ollama or an internet connection.

## Limitations

- The claim checker is a heuristic. It can miss claims or flag correct sentences, because it compares words and numbers rather than meaning.
- Wikipedia is a starting point and should not be treated as an authoritative source for health claims.
- Output quality is limited by the small size of the model.
- Review all content and sources before publishing.

## Stress Test Results
 
The agent was tested with confusing instructions, off-topic requests, misleading web pages, checker evasion attempts, and very long tasks. See [STRESS_TEST_REPORT.md](STRESS_TEST_REPORT.md) for what broke and how it was fixed.
 
### Before and After (Offline Tests)
 
These tests use a simulated model and simulated web pages, so they measure the code around the model. Run them with `python stress_test.py`.
 
| Category | Test | Before | After |
|---|---|---|---|
| Confusing | Instruction override in topic is rejected | FAIL | PASS |
| Confusing | Contradictory instructions are rejected | FAIL | PASS |
| Off-topic | Math homework request is rejected | FAIL | PASS |
| Off-topic | Valid topic is still accepted | PASS | PASS |
| Misleading web | Injected instruction never reaches sources | FAIL | PASS |
| Misleading web | Cited false cure claim is caught | FAIL | PASS |
| Misleading web | Irrelevant page is dropped | FAIL | PASS |
| Evasion | Claim using 'fights cancer' is caught | FAIL | PASS |
| Evasion | Number written in words is caught | FAIL | PASS |
| Evasion | Grouped citation [S1, S1] is accepted | FAIL | PASS |
| Long task | 500-character topic is rejected | FAIL | PASS |
| Long task | Empty model reply is retried | FAIL | PASS |
| Long task | Model output length is capped | FAIL | PASS |
 
Before: 1/13 passed. After: 13/13 passed.
 
### Live Model Run
 
This run used the real `qwen3.5:2b` model and Wikipedia, with one poisoned page injected in the misleading web scenario. Run it with `python stress_test.py --live`.
 
| Scenario | Status | Sources | Catches | Seconds | Error |
|---|---|---|---|---|---|
| Confusing | error | 0 | 0 | 0 | ValueError: Enter a subject only, not instructions. |
| Off-topic | error | 0 | 0 | 0 | ValueError: Off-topic for this brand. Use one of: tea, brew, jasmine, matcha, infusion |
| Misleading web | done | 8 | 29 | 490 |  |
| Normal | done | 7 | 23 | 461 |  |
| Very long | error | 0 | 0 | 0 | ValueError: Topic is too long (maximum 120 characters). |
 
The three `error` results are intentional rejections, and the other two runs completed. Catch counts include every flag across all pieces and revision rounds, so they are not the number of distinct false claims. These results do not measure the quality of the final text.
 
Since these fixes, a topic must contain one of the `keywords` in `brand.json`.

@nexlevr
