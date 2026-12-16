# Browser snippets (Claude in Chrome, javascript_tool)

Run these in a tab on the engine's own domain (chatgpt.com or perplexity.ai), signed in as the user where needed. Never return raw conversation JSON into the chat: the extension's output filter blanks tokens and query strings and truncates long output. Always download it to a file and read the file from disk.

## ChatGPT: send a prompt in a background tab

Prefill with the URL, then click Send by script. Background tabs ignore typed keys, so keyboard Enter only works in the front tab.

```
navigate: https://chatgpt.com/?temporary-chat=true&q=<url-encoded prompt>
wait 3-4s
js: const b=document.querySelector('button[aria-label="Send"]'); b&&b.click(); !!b
```

The first temporary chat of a session shows a "Temporary chat" notice (click Continue) and a "Personalized" menu at top right. Pick **Unpersonalized** ("Ignores memory, plugins and custom instructions"). The choice sticks for later temporary chats; confirm with `document.body.innerText.includes('Unpersonalized')` before each batch. If the Send button is missing, a popup (model launch notice) is probably covering the page: take a screenshot and close it.

Read conversation ids from the tab URLs (`/c/<id>`) via tabs_context once answers start.

## ChatGPT: export conversations as one bundle download

```
const P=[["<conv id>","<file name>.json"], ...];
const s=await fetch('/api/auth/session').then(r=>r.json());
const b={files:{}};
for(const [id,n] of P){
  let j,t=0; do{ j=await fetch('/backend-api/conversation/'+id,{headers:{Authorization:'Bearer '+s.accessToken}}).then(r=>r.json()); t++; if(!j.mapping) await new Promise(r=>setTimeout(r,2000)); }while(!j.mapping&&t<4);
  b.files[n]=j;
}
const blob=new Blob([JSON.stringify(b)],{type:'application/json'});
const a=document.createElement('a'); a.href=URL.createObjectURL(blob); a.download='<Client>_AEO_<date>_<engine>_bundle.json'; document.body.appendChild(a); a.click();
Object.entries(b.files).map(([n,f])=>[n,!!f.mapping])
```

One bundle avoids Chrome's "allow multiple downloads" prompt. The endpoint returns intermittent 500s, hence the retry. Temporary chats are fetchable through the same endpoint.

## ChatGPT: how the JSON is laid out (new format, Dec 2026)

- `mapping` holds every message. Pages ChatGPT read are in `message.metadata.search_result_groups[].entries[]` (url, title, snippet, `ref_id`).
- Citations are inline in the final answer text as `turn<turn_index><ref_type><ref_index>` (e.g. `turn895215search0`). Map them to entries via `ref_id`. Refs with `view` type often have no entry (pages opened directly).
- Search terms: older responses keep `search_query[].q`; the newer model stores web tool calls with empty content. Hooking fetch, WebSocket and EventSource in the page did not capture the stream (it runs outside the page), and asking ChatGPT afterward gets "I don't have access." Record the gap; do not invent queries.
- `memory_scope` reflects the account setting, not whether the chat was unpersonalized. Record mode in the run log instead.

## Perplexity

Use it logged out (no personalization). Decline non-essential cookies. Type the prompt in the front tab, press Enter, wait ~15s. The session id is the last URL segment (`/session/<id>` logged out, `/search/<slug>` signed in).

```
const id=location.pathname.split('/').pop();
const j=await fetch('/rest/thread/'+id+'?with_schematized_response=true&limit=10').then(r=>r.json());
// download j as a file, same pattern as above
```

Without the query string the response has no blocks. `entries[0].blocks` holds `plan_block.steps` (search steps; logged-out quick mode searches the prompt as typed), `web_results` (pages read), and the answer in `markdown_block.answer`. `entries[0].personalized` should be false.

## Crawler view of a brand's pages

From a tab on the brand domain:

```
const r=await fetch(path); const html=await r.text(); const d=new DOMParser().parseFromString(html,'text/html');
// JSON-LD types, title, meta description, h1/h2, robots meta, canonical
// strip script/style/noscript/svg, then read body textContent = what a non-JS crawler sees
```

Check: robots.txt on every domain the brand owns (paid lander domains are often `Disallow: /`), Product/ProductGroup schema and aggregateRating on every product page, FAQ answers that state numbers, prices and savings present in raw HTML (watch for unfilled placeholders like `{savings}`), and nutrition facts as text, not images.
