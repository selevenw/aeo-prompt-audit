# AEO prompt audit

A Claude skill for finding out what ChatGPT and Perplexity tell buyers about your brand, and what to do about it.

It asks an AI engine the questions your buyers ask, saves the full data behind every answer (every page the engine read, which pages it cited, and the answer itself), and turns that into actions for AEO, SEO, content, landing pages, paid creative and competitor tracking.

It started from the "right-click, Inspect, Network tab, copy the JSON" trick for seeing what ChatGPT searched. This automates that trick and adds a second engine, repeat runs, a run history and a review step.

## What it does

1. Runs a saved prompt set through ChatGPT (temporary chats, personalization off) and Perplexity (logged out), twice per prompt.
2. Exports every conversation as JSON, one file per prompt per run, with names you can sort and compare across months.
3. Runs `scripts/analyze.py` over the files. You get brand mentions and rank, pages read vs cited, the third-party lists your brand is missing from, shopping cards, the labels the engine uses for you and competitors, and the objections it raises.
4. Checks your own pages the way a crawler sees them: robots.txt, product data, prices and FAQ numbers in the raw HTML.
5. Builds a Word summary with `scripts/build_summary.js`, plus a Slack summary and a zip archive.
6. Runs a final review covering data, compliance and voice before anything ships.

## Requirements

- Claude with browser control (Claude in Chrome) and file access to your Downloads folder
- A ChatGPT account (any plan with search); Perplexity runs logged out
- Python 3 (standard library only) and Node with the `docx` package

## Use

Add the folder as a skill, then ask Claude to "run the AEO audit for <brand>". It asks for the brand name, domain, prompt set and storage folder (Google Drive or local), then follows `SKILL.md`.

You can also run the analyzer on its own:

```
python3 -I scripts/analyze.py --raw runs/chatgpt_r1 --brand-regex "your ?brand" --brand-domain yourbrand.com --out out/
node scripts/build_summary.js assets/example_summary_spec.json summary.docx
```

## Known limits

- ChatGPT's newer models store their web search terms empty in the saved conversation, and the live stream can't be read from the page. The analyzer captures search terms when they're present and records the gap when they aren't.
- One run per prompt is noisy. Run each prompt at least twice.
- Account memory skews results toward brands you've discussed. Use temporary chats with personalization off.
- The ChatGPT and Perplexity endpoints used here are not public APIs and can change without notice.

## License

MIT. See `LICENSE`.
