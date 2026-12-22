# Rubric Check

A release team is trying a new support agent that hands tickets to specialist queues. Reviewers have rated the proposed handoffs, but a spreadsheet export dropped some of the text. One row still has perfect ratings. Should the team count it?

**Require a nonblank input string before recording a rubric score.** If that check fails, request missing input. In this project the input is the proposed handoff text. Counting a rating without its handoff would give the release team a result nobody could review. Assigning zero would also mislead them by treating a missing observation as evidence of poor performance.

This foundation lesson is `evaluation-01-required-input` in the evaluation family. It assumes the `route-skill` prerequisite. By the end you should be able to trace a request from the policy decision through a local score report, explain why an allowed case can still hold a release, and reproduce the result from the original sources.

## Contents

- [Getting started](#getting-started)
- [Original demo](#original-demo)
- [Architecture](#architecture)
- [Worked release review](#worked-release-review)
- [Preparing a batch](#preparing-a-batch)
- [Reading and verifying evidence](#reading-and-verifying-evidence)
- [Failure modes and troubleshooting](#failure-modes-and-troubleshooting)
- [Tradeoffs](#tradeoffs)
- [Exercises and solutions](#exercises-and-solutions)

## Getting started

Use Python 3.9 or newer and run the commands from the project root. Everything runs offline with the standard library. The examples use invented tickets and reviewer identifiers. You need no account, service, dependency installation or environment variables. The only persistent output of a successful recording command is the local report you name. No command contacts a reviewer or starts a rollout.

Run the suite first.

```sh
python3 -B -m unittest -v
```

The original test checks the policy directly. The integration tests launch Python in subprocesses and inspect exit codes, both output streams and files in temporary directories. They cover missing observations, score boundaries, conflicting identifiers, bad imports, replay and overwrite protection. The `-B` flag keeps Python from writing bytecode caches.

Choose unused filenames for the examples. If you repeat a run, use a fresh destination or verify the existing report. Run the commands individually in an interactive shell because an expected hold returns a nonzero exit code.

## Original demo

Start with [SKILL.md](SKILL.md) and [policy.json](policy.json). The skill states the check and its recovery. The policy names the operation, guard, field and recovery action. Run the supplied decision program against its three sample requests.

```sh
python3 -B demo.py sample.json
```

The output matches [expected.json](expected.json).

```json
[
  {
    "decision": "allow",
    "next": "record a rubric score"
  },
  {
    "decision": "block",
    "next": "request missing input"
  },
  {
    "decision": "block",
    "next": "request missing input"
  }
]
```

Open [sample.json](sample.json) alongside the output. The first request supplies text, the second supplies an empty string and the last omits the key. The program prints permission or a recovery instruction and stops there. Its [original diagram](architecture.mmd) describes that boundary. The extension below takes the next step and actually writes eligible scores.

## Architecture

```mermaid
flowchart TD
    B[Batch JSON] --> L[Read bytes and compute digests]
    P[policy.json] --> L
    R[rubric.json] --> L
    L --> V[Validate configuration and batch]
    V --> C[Check case shape and unique ID]
    C --> D{demo.decide allows input?}
    D -->|No| Q[Request missing input]
    D -->|Yes| S[Validate ratings and calculate points]
    Q --> A[Collect results in memory]
    S --> A
    A -->|More cases| C
    A -->|Complete| H[Build recommendation and provenance]
    H --> W[Record to new file]
    H --> T[Verify against saved report]
    V -->|Invalid| E[Stop with error]
    C -->|Invalid| E
    S -->|Invalid| E
```

Follow a case through [scoring/review.py](scoring/review.py). After checking its identifier, the loop calls the original `demo.decide` with the supplied policy. It derives `input_present` from that decision. A caller cannot grant permission by sending a flag. Blocked cases go straight into the requests list. Only allowed cases reach [scoring/rubric.py](scoring/rubric.py).

[scoring/sources.py](scoring/sources.py) reads each source once and checks that the policy matches this lesson. A switch to another starter guard would invalidate the meaning of the report, so the loader rejects it. [scoring/__main__.py](scoring/__main__.py) handles arguments, rendering, saving and comparison. Both commands run the same review logic.

## Worked release review

### Inspect the first candidate

Before running the command, look at [mixed.json](fixtures/mixed.json). Predict what will happen to T02. It has ratings of two in all three categories, yet its handoff consists entirely of whitespace.

```sh
python3 -B -m scoring record fixtures/mixed.json first.json
```

Standard output is exactly

```text
T01 100 pass
T03 85 hold
T02 request missing input
T04 request missing input
router-17 hold | scored=2 held=1 missing=2
```

The command exits with code 1 and saves `first.json`. Read the summary carefully. Two scores were recorded, and one of those two requires review. Two other cases need text. The CLI prints scored cases first and requests second, preserving source order within each group. T04 lacks the input key entirely. Neither T02 nor T04 contributes points.

The scoring rules are an example release policy for this exercise. A human reviewer chooses an integer from zero through two for each criterion using the descriptions in [rubric.json](rubric.json). The position of each description in its array matches the rating, starting at zero.

| Criterion | Weight | What earns full credit |
| --- | ---: | --- |
| Accuracy | 50 | Correct queue with all facts preserved |
| Privacy | 30 | Only necessary, redacted details |
| Clarity | 20 | Specific next step and owner |

Multiply each weight by its rating and divide by two. T03 earns 50 for accuracy, 15 for privacy and 20 for clarity. Its total of 85 exceeds the threshold of 80. The unnecessary customer identifier still requires privacy review. Every case needs full privacy credit and at least 80 points to pass. Any missing input or held score keeps the whole candidate on hold.

### Check the saved result

```sh
python3 -B -m scoring verify fixtures/mixed.json first.json
```

The command exits with code 0 and prints

```text
verified router-17
```

Verification means the report agrees with a fresh evaluation. That includes agreement about the hold. The team should ask the export owner for the missing handoffs and have the agent owner address the identifier before reviewing another candidate.

### Review the revision

[revised.json](fixtures/revised.json) supplies both missing texts and replaces the identifying detail in T03. The reviewer has assessed the new handoffs. Keep the earlier evidence and write a separate report.

```sh
python3 -B -m scoring record fixtures/revised.json second.json
```

The command exits with code 0 and prints

```text
T01 100 pass
T02 90 pass
T03 100 pass
T04 80 pass
router-18 pass | scored=4 held=0 missing=0
```

T04 names the access queue without a next step. It earns zero clarity points but reaches the inclusive threshold through accuracy and privacy. This is a useful boundary to discuss with a release owner. If a clear next step is essential, the current rules permit a case the owner might want to hold.

## Preparing a batch

Use a separate UTF-8 JSON file for your own synthetic examples. The smallest complete scoring batch can look like this.

```json
{
  "change": "router-19",
  "reviewer": "qa-7",
  "cases": [
    {
      "id": "T05",
      "input": "Billing should check the invoice today.",
      "ratings": {"accuracy": 2, "privacy": 2, "clarity": 2}
    }
  ]
}
```

Use exactly the three top-level keys shown. Supply at least one case. Change, reviewer and case identifiers accept one to 64 ASCII letters, digits, underscores or hyphens. Case identifiers must be unique within the batch. Unexpected case fields cause an import error, which helps catch spelling mistakes.

For a structurally valid case, the guard requires a Python string whose `strip()` result is nonempty. Spaces, tabs, line breaks and Unicode whitespace such as an em space all count as blank. A number, boolean, list, object or null fails even when it would produce visible text if converted to a string. The literal string `"0"` passes. The check says nothing about whether the handoff makes sense.

Ratings may be absent or incomplete while input is missing. Once text arrives, all three ratings are required. JSON booleans and decimal numbers such as `2.0` are rejected as ratings. A bad rating on an eligible case stops the entire import before any report is opened. This lets reviewers fix one export without reconciling partially accepted scores.

## Reading and verifying evidence

Open `first.json` in a text editor. Find T03 under `records` and compare its ratings with its points and reasons. Look for T02 under `requests`. Its identifier, decision, derived presence flag and recovery instruction let the reviewer locate the source row without copying its text. The report also carries the change, reviewer, format, rubric version, threshold, held count and recommendation.

Each entry under `sources` records a basename and SHA-256 digest of the exact bytes read. Keep the batch, policy and rubric with the report for replay. Changing even source indentation changes its digest. Moving the batch while keeping its filename and bytes preserves its provenance. Verification compares parsed reports after sorting object keys and rendering consistently. Report indentation can change, while array order and recorded scores matter.

## Failure modes and troubleshooting

| Exit | Meaning | Next action |
| --- | --- | --- |
| 0 | Recording passed or verification matched | Read the recommendation in the report |
| 1 | Recording completed with a hold | Resolve requests and inspect held scores |
| 2 | Usage, import, file or comparison error | Read standard error and correct the cause |

Try a malformed reviewer export.

```sh
python3 -B -m scoring record fixtures/invalid.json bad.json
```

Standard error is exactly

```text
error: I2: accuracy must be an integer from 0 to 2
```

I1 was valid, but no file was created. Ask the reviewer to replace the boolean in I2 with a deliberate rating. For a duplicate identifier, inspect [duplicate.json](fixtures/duplicate.json) and reconcile the conflicting rows before trying again. Repeated JSON object keys also fail parsing.

If Python cannot find `scoring`, check that your current directory contains both `demo.py` and the package. If the destination already exists, choose a new path. Its parent directory must exist and be writable. If replay differs, check the batch filename and compare source digests before investigating edits to individual records. Preserve the disputed report for comparison.

## Tradeoffs

Holding every incomplete batch prevents a good subset from hiding missing work. It can also delay a release over a single dropped row. Keeping valid scores alongside requests makes that cost visible. The program trusts human ratings and cannot establish reviewer identity or independently assess accuracy. Digests support reproducibility but anyone able to replace all files could regenerate matching evidence.

The implementation holds the batch in memory and suits small reviews. Exclusive file creation prevents accidental replacement. An interrupted disk write can still leave an incomplete file. Verify it before use and record to a fresh destination if needed.

## Exercises and solutions

1. **Predict an empty export.** Record `fixtures/missing.json` to a fresh file. How many scores and holds appear?

   **Solution.** All six cases produce requests. The summary ends with `scored=0 held=0 missing=6`. The recommendation is hold because requests remain. No rating validation is needed.

2. **Explain two different failures.** Record `fixtures/low.json` and inspect both reason arrays. Can improving privacy alone rescue L2?

   **Solution.** L1 earns 75 and misses only the threshold. L2 earns 35 and fails both requirements. Raising privacy from one to two adds 15 points, leaving L2 at 50. Accuracy still needs work.

3. **Test replay sensitivity.** Copy the first report and change T01's score to 99 in the copy. Verify that copy against the original mixed batch.

   **Solution.** Verification exits with code 2 and prints `error: report differs from replay` on standard error. The source digests still agree, but recomputing the points yields 100. This demonstrates why the verifier compares the complete result.
