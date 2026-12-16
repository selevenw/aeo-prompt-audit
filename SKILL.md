---
name: aeo-prompt-audit
description: Test how ChatGPT and Perplexity answer a brand's buyer questions, save every conversation's JSON as run history, mine it for AEO, SEO, content, creative and competitor actions, and ship a Word summary, Slack actions and a zip.
---

# AEO prompt audit

Brand-agnostic: everything client-specific comes from the config below and the client's prompt set. Files in `assets/` are templates for a fictional brand, not defaults.

Ask AI engines the questions a brand's buyers ask, save the full data behind every answer, and turn it into actions. Built from the "right-click, Inspect, Network tab, copy the JSON" method, automated and extended.

Read `references/browser_snippets.md` before touching the browser. Every number in a deliverable comes from `scripts/analyze.py` output or a live page check, never from memory.

## Config (confirm before running)

| Setting | Example |
|---|---|
| Client name (file prefix) | `Saltwave` |
| Brand regex | `salt ?wave` |
| Brand domain(s), and any lander domains | `saltwave.example`, `go.saltwave.example` |
| Prompt set | The client's saved set, or build one (below). `assets/example_promptset.json` shows the format. |
| Compliance frame | The client's frame (e.g. FTC general, FDA food/supplement rules, OPDP for pharma) |
| Storage | Any folder: the client's Google Drive folder or a local folder. Ask once, then reuse. |
| Engines | ChatGPT (required), Perplexity (default on) |
| Runs per prompt | 2 |

Echo `Client | brand domain | storage location` before running. If the domain doesn't match the client, stop.

## 1. Prompt set

Reuse the client's saved set so runs compare like for like. New prompts get added with new ids; existing prompts are never reworded. For a new client, write 25 to 30 prompts across:
- category heads ("best X", "best X in 2026")
- use cases and audiences (kids, travel, shifts, sport, gifting, seasonal)
- format alternatives ("X that aren't drinks", "gummies or chews")
- objection prompts (low sugar, no artificial sweeteners, price)
- head-to-heads and alternatives ("Brand vs Competitor", "Competitor alternatives")
- brand reputation ("Is Brand worth buying? What do reviews say?")
- retail ("best X on Amazon or at Target")

Save as `<Client>_AEO_promptset_v<n>.json` in the storage folder.

## 2. Run ChatGPT

- If several browsers are connected, use the one the user prefers. The user must be signed in to ChatGPT.
- Clean mode: a temporary chat set to **Unpersonalized**. If temporary chats stall, fall back to regular chats and mark the run "memory on" in the run log; results then skew toward brands the account has discussed.
- Open one tab per prompt per run, prefill with `?temporary-chat=true&q=`, and click Send by script. Run each prompt twice, in separate chats.
- Wait until every answer finishes (about 1 to 2 minutes), then read conversation ids from the tab URLs.

## 3. Run Perplexity

Logged out, one prompt at a time in the front tab, cookies declined. Capture each thread JSON (see snippets).

## 4. Export and name

- Ask the user before downloading, giving file count, source and rough size.
- Download one bundle per engine (see snippets), stage it from Downloads with the device bridge, and split it into one file per conversation:
  `<Client>_AEO_<YYYY-MM-DD>_<engine>_r<run>_p<NN>_<slug>.json`, where engine is `chatgpt`, `chatgpt-temp` or `perplexity`.
- Check every file parses and holds data (`mapping` for ChatGPT, `entries` for Perplexity). Re-pull any that fail.
- Append the run to `run_log.json` in the storage folder: one running file, never a new log per run.

## 5. Analyze

```
python3 -I scripts/analyze.py --raw <raw dirs> --brand-regex "<regex>" --brand-domain <domain> --out <out dir>
```

It writes `analysis.json`: per-prompt mention and rank, pages read and cited, domain table (read vs cited, cited when the brand was absent), brand pages by citations, competitor pages cited, third-party roundups and whether the brand is in them, competitor picks, the positioning labels each answer gives, brand objection sentences, shopping cards (chats with cards, merchants), platform counts and domains read but never cited. Compare to the previous run in the run log when there is one.

## 6. Audit the brand's own pages as a crawler sees them

Fetch raw HTML (no JavaScript) for the most-cited brand page, the homepage, every product and flavor page, the FAQ, reviews and blog. Also read robots.txt on every brand domain. Check:
- product schema with price, stock and rating on every product page
- FAQ answers that state the actual numbers
- price and savings present in raw HTML, with no unfilled placeholders
- nutrition or specs as text, consistent across pages
- titles and meta descriptions, alt text
- claims that need review under the client's compliance frame

## 7. Mine every lens

- **AEO:** which brand pages earn citations, what format the winners' cited pages use (own product pages, FAQ and knowledge-base pages), authority sources read but never cited.
- **Sites to get on:** third-party roundups and comparison sites that were read but don't list the brand, retailer and product-data pages that get cited.
- **Paid and creative:** the AI's own positioning labels for the brand as a hook bank, the objections it repeats, price framing.
- **Content and landers:** questions lost and why (no page found, dropped on a spec, product-fit), use cases the brand already owns.
- **Competitors:** direct and adjacent brands, the label each one owns, new entrants.

Separate fixable losses from product-fit losses. Label anything inferred.

## 8. Deliverables

Three files, all named `<Client>_AEOAudit_<YYYY-MM-DD>_v<n>`, filed in the storage folder. Also paste the Slack summary into chat in the final reply.

**Word summary.** Write a spec JSON (see `assets/example_summary_spec.json`), then run `node scripts/build_summary.js spec.json out.docx`. Render it to images and look at every page. Structure:
1. **How I ran this:** why it matters, how the questions were picked, what was saved (pages read, pages cited, answers), the crawler-view site check, and the limits (memory mode, runs per prompt, engines).
2. **What I found:** where the brand shows up, which pages earn citations, a table of lost questions (why, and who was recommended instead), and why it loses.
3. **What I'd do:** a numbered list in order of impact, each with an owner role in parentheses.
4. **Claims to send for review.**
5. **Appendix:** every question, with the brand's result.

Write it so it doesn't read as AI-made:
- prose paragraphs in the user's first-person voice; no bold lead-ins, no "short version" or label stacks
- bullets only for true lists, tables only for row-by-row comparisons
- plain black headings, short sentences, every technical term defined once in plain words
- no bylines, provenance notes or tool names

**Slack summary.** A text file in Slack formatting:
- a bold title and short bold section headers (what's working, fix first, build next, get listed, claims, ads), one line per action, numbers kept to the headline ones
- the memory or mode caveat next to the headline mention rate
- the same plain voice as the doc
- post it through a Slack connection if the user asks, so bullets render as real list items

**Zip.** Raw JSON, `analysis.json` per batch, a per-prompt CSV, the prompt set, the run log, the docx and the Slack text.

**Drafting rules learned from review** (apply on the first draft):
- Put the memory or mode caveat next to the headline mention rate.
- Verify every quoted objection is about the brand, not a neighboring product in the same answer. Mark inferred loss reasons as "likely."
- AI-generated labels are hook ideas only. Ads must never say or imply ChatGPT or AI recommends the brand.
- Comparison pages: mark them as brand-written, use dated, current competitor data, compare per stated serving, no logos.
- Outreach to roundup sites: samples and data only; any paid placement or free-product link has to be disclosed by the site.
- Every row in a loss table must be accounted for in the text under it.
- Run recommended copy through the client's compliance frame. Example for food and supplement brands: no "low sugar" (FDA defines no such claim); "reduced" needs 25% less than a similar named food, with percent and grams shown; "made with organic" needs a certified product that's at least 70% organic; no "healthy" or "healthier" on the brand's own pages; no treatment claims (hangovers, nausea, medical conditions, children's hydration).

## 9. Final eval (required before sharing)

1. Re-count every headline number with a second, independent query over the raw JSON, and correct any mismatch.
2. Check every product number, price and quote in the summary against the live page or the answer text.
3. Run the client's compliance frame over recommended copy and flagged site claims.
4. Have separate reviewers read the finished docx and Slack text for data, compliance and voice (the deliverable-critic skill), then fix what they find.
5. State the caveats in the summary: memory mode, runs per prompt, engines covered, search terms missing.

## Gotchas

- The Chrome extension's output filter blanks tokens and query strings and truncates long results. Move data by file download, never through chat output.
- Background tabs ignore keys; click Send by script. Model launch popups block the Send button.
- `/backend-api/conversation/<id>` returns intermittent 500 errors; retry.
- Read is not cited. Third-party listings that ChatGPT reads often can still earn zero citations. Report both numbers.
- Paid lander domains often block all crawlers in robots.txt. Content for AI search belongs on the main domain.
- Count only `amazon.com` itself as Amazon retail; music., aws. and wfm. subdomains are not product pages.
- Verify every objection quote is about the brand, not a neighboring product in the same answer. Label inferred loss reasons ("likely").
- Memory can leak into answers even in a run labeled regular (e.g. "for your son"). Search answers for second-person personal details and report any as evidence of bias.
- Never change account settings (memory, personalization defaults) without asking; per-chat Unpersonalized is fine.
