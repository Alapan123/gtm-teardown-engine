import json
import re
import time
from datetime import datetime, timezone
from urllib.parse import urlparse, quote_plus

import requests
import streamlit as st
from bs4 import BeautifulSoup


st.set_page_config(page_title="GTM Tear-Down Engine", page_icon="🔎", layout="wide")

if "app_theme" not in st.session_state:
    st.session_state["app_theme"] = "Matrix Dark"
with st.sidebar:
    st.markdown("### Appearance")
    st.radio("Theme", ["Matrix Dark", "Clean Light"], horizontal=True, key="app_theme", label_visibility="collapsed")

if st.session_state["app_theme"] == "Matrix Dark":
    st.markdown("""<style>
    :root { color-scheme: dark; }
    .stApp { background: #030806; color: #b5ffcf; font-family: 'Courier New', monospace; }
    .stApp:before { content: 'POSITIONING  SEGMENTATION  BRAND EQUITY  RETENTION  CONVERSION  LIFETIME VALUE  DIFFERENTIATION  FUNNEL  CAC  GTM  POSITIONING  SEGMENTATION  BRAND EQUITY  RETENTION  CONVERSION  LIFETIME VALUE  DIFFERENTIATION  FUNNEL  CAC  GTM'; position: fixed; inset: 0; z-index: -1; pointer-events: none; color: #36ff7a; opacity: .035; font: 700 16px/3 'Courier New', monospace; word-spacing: 24px; overflow: hidden; }
    [data-testid='stHeader'], [data-testid='stSidebar'], [data-testid='stMain'], [data-testid='stVerticalBlock'] { background-color: transparent; }
    [data-testid='stSidebar'] { background: #07110c; border-right: 1px solid #174b2c; }
    h1,h2,h3,h4,p,li,label,.stMarkdown { color: #c5ffd8; font-family: 'Courier New', monospace; }
    h1 { color: #5cff91 !important; text-shadow: 0 0 14px #19a64a; }
    [data-testid='stMetricValue'] { color: #63ff9a; }
    .stButton>button, .stDownloadButton>button { background: #0b2012; color: #75ff9f; border: 1px solid #34d66b; border-radius: 8px; }
    .stButton>button:hover, .stDownloadButton>button:hover { background: #12351d; color: white; border-color: #7cff9e; }
    input, textarea, [data-baseweb='select'] > div { background: #08130d !important; color: #d4ffe0 !important; border-color: #23663b !important; }
    [data-testid='stDataFrame'] { border: 1px solid #23663b; }
    [data-testid='stTabs'] button { color: #8fffae; }
    [data-testid='stAlert'] { background: #102217 !important; border: 1px solid #34d66b !important; }
    [data-testid='stAlert'] p, [data-testid='stAlert'] div { color: #d8ffe3 !important; }
    [data-testid='stRadio'] label, [data-testid='stRadio'] p { color: #9affb4 !important; }
    </style>""", unsafe_allow_html=True)
else:
    st.markdown("""<style>
    :root { color-scheme: light; }
    .stApp { background: #f4f8f5; color: #183326; font-family: 'Segoe UI', sans-serif; }
    [data-testid='stHeader'], [data-testid='stSidebar'], [data-testid='stMain'], [data-testid='stVerticalBlock'] { background-color: transparent; }
    [data-testid='stSidebar'] { background: #e8f1eb; border-right: 1px solid #d1e2d6; }
    h1,h2,h3,h4,p,li,label,.stMarkdown { color: #183326; }
    h1 { color: #147a3d !important; }
    [data-testid='stMetricValue'] { color: #147a3d; }
    .stButton>button, .stDownloadButton>button { background: #e4f4e9; color: #145a32; border: 1px solid #76bd8d; border-radius: 8px; }
    .stButton>button:hover, .stDownloadButton>button:hover { background: #d3eedb; color: #0b4526; }
    input, textarea, [data-baseweb='select'] > div { background: white !important; color: #183326 !important; border-color: #b7d5c0 !important; }
    [data-testid='stDataFrame'] { border: 1px solid #c5ddcc; }
    [data-testid='stTabs'] button { color: #236a40; }
    [data-testid='stAlert'] { background: #eaf5ed !important; border: 1px solid #9ecbab !important; }
    [data-testid='stAlert'] p, [data-testid='stAlert'] div { color: #193d28 !important; }
    </style>""", unsafe_allow_html=True)

st.title("AI-Powered GTM & Competitor Tear-Down")
st.caption("A source-aware first pass at understanding a company's positioning, pricing, and go-to-market.")


def clean_url(value):
    value = value.strip()
    if value and not urlparse(value).scheme:
        value = "https://" + value
    parsed = urlparse(value)
    return value if parsed.scheme in {"http", "https"} and parsed.netloc else ""


def scrape_site(url):
    headers = {"User-Agent": "Mozilla/5.0 (compatible; GTMResearch/1.0)"}
    response = requests.get(url, headers=headers, timeout=12)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript", "svg"]):
        tag.decompose()
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    desc = soup.find("meta", attrs={"name": re.compile("description", re.I)})
    description = desc.get("content", "") if desc else ""
    text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))[:12000]
    return {"url": url, "title": title, "description": description, "text": text}


def web_search(query, limit=3):
    response = requests.get(
        "https://html.duckduckgo.com/html/", params={"q": query},
        headers={"User-Agent": "Mozilla/5.0 (compatible; GTMResearch/1.0)"}, timeout=15,
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    results = []
    for row in soup.select(".result")[:limit]:
        link, snippet = row.select_one("a.result__a"), row.select_one(".result__snippet")
        if link and link.get("href"):
            results.append({"title": link.get_text(" ", strip=True), "url": link["href"], "snippet": snippet.get_text(" ", strip=True) if snippet else ""})
    return results


def deep_research(names, source_list, max_pages=10, on_update=None):
    topics = ["services pricing reviews brand positioning advertising news expansion customers"]
    found, seen = [], {s["url"].split("#")[0].rstrip("/") for s in source_list}
    total_queries = len(names) * len(topics)
    query_number = 0
    for name in names:
        for topic in topics:
            query_number += 1
            query = f'"{name}" {topic}'
            try:
                results = web_search(query, limit=4)
            except requests.RequestException:
                found.append(f"Search unavailable for: {query}")
                if on_update:
                    on_update(f"Searched {query_number}/{total_queries}: no results (search unavailable).", found)
                continue
            for item in results:
                url = item["url"].split("#")[0]
                normalized = url.rstrip("/")
                if normalized not in seen:
                    seen.add(normalized)
                    sid = f"S{len(source_list) + 1}"
                    source_list.append({"title": item["title"] or url, "url": url})
                    page_text = ""
                    if len([x for x in source_list if x.get("fetched")]) < max_pages:
                        try:
                            page = scrape_site(url)
                            page_text = page["text"][:900]
                            source_list[-1]["fetched"] = True
                        except requests.RequestException:
                            pass
                    found.append(f"[{sid}] {item['title']} | {item['snippet'][:350]} | Extract: {page_text} | {url}")
            if on_update:
                on_update(f"Searched {query_number}/{total_queries}: {query}", found)
    return found


def call_model(provider, api_key, prompt):
    if provider == "Groq":
        endpoint = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        body = {"model": "openai/gpt-oss-20b", "messages": [{"role": "user", "content": prompt}], "response_format": {"type": "json_object"}, "max_completion_tokens": 3000, "temperature": 0.2}
    elif provider == "Claude":
        endpoint = "https://api.anthropic.com/v1/messages"
        headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
        body = {"model": "claude-sonnet-4-6", "max_tokens": 3000, "messages": [{"role": "user", "content": prompt}]}
    else:
        endpoint = "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent"
        headers = {"Content-Type": "application/json", "X-goog-api-key": api_key}
        body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2, "maxOutputTokens": 3000}}
    for attempt in range(3):
        try:
            response = requests.post(
                endpoint,
                headers=headers,
                json=body,
                timeout=(15, 180),
            )
            if response.status_code in {429, 500, 502, 503, 504} and attempt < 2:
                time.sleep(2 ** (attempt + 1))
                continue
            response.raise_for_status()
            payload = response.json()
            content = (payload["choices"][0]["message"]["content"] if provider == "Groq" else payload["content"][0]["text"] if provider == "Claude" else payload["candidates"][0]["content"]["parts"][0]["text"])
            try:
                return parse_json_response(content)
            except json.JSONDecodeError:
                repair_text = "Repair this as a complete valid JSON object. Return JSON only.\n\n" + content[:18000]
                repair_body = ({"model": "openai/gpt-oss-20b", "messages": [{"role": "user", "content": repair_text}], "response_format": {"type": "json_object"}, "max_completion_tokens": 3500} if provider == "Groq" else {"model": "claude-sonnet-4-6", "max_tokens": 3500, "messages": [{"role": "user", "content": repair_text}]} if provider == "Claude" else {"contents": [{"parts": [{"text": repair_text}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.0, "maxOutputTokens": 3500}})
                repair = requests.post(endpoint, headers=headers, json=repair_body, timeout=(15, 180))
                repair.raise_for_status()
                repair_payload = repair.json()
                repaired = (repair_payload["choices"][0]["message"]["content"] if provider == "Groq" else repair_payload["content"][0]["text"] if provider == "Claude" else repair_payload["candidates"][0]["content"]["parts"][0]["text"])
                try:
                    return parse_json_response(repaired)
                except json.JSONDecodeError as exc:
                    raise RuntimeError("Gemini returned malformed report data, and its repair attempt failed. Try generating the report again.") from exc
        except requests.Timeout:
            if attempt == 2:
                raise RuntimeError("Gemini took too long after 3 attempts. Please try again shortly.")
            time.sleep(2 ** (attempt + 1))
        except requests.ConnectionError:
            if attempt == 2:
                raise RuntimeError("Could not connect to Gemini after 3 attempts. Check your internet connection and try again.")
            time.sleep(2 ** (attempt + 1))


def parse_json_response(content):
    cleaned = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", content.strip(), flags=re.I)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start >= 0 and end > start:
            return json.loads(cleaned[start:end + 1])
        raise


def report_markdown(company, report, sources):
    lines = [f"# GTM Tear-Down: {company}", f"_Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}_", ""]
    for section, value in report.items():
        lines.append(f"## {section.replace('_', ' ').title()}")
        if isinstance(value, list):
            lines.extend(f"- {item}" for item in value)
        elif isinstance(value, dict):
            for key, item in value.items():
                lines.append(f"### {key.title()}")
                lines.extend(f"- {entry}" for entry in item) if isinstance(item, list) else lines.append(str(item))
        else:
            lines.append(str(value))
        lines.append("")
    lines += ["## Sources", *[f"- [{s['title'] or s['url']}]({s['url']})" for s in sources]]
    return "\n".join(lines)


with st.sidebar:
    st.header("Research setup")
    provider = st.selectbox("AI provider", ["Groq", "Gemini", "Claude API"], help="Claude Pro does not include Claude API usage; Anthropic API billing is separate.")
    provider = "Claude" if provider == "Claude API" else provider
    api_label = {"Groq": "Groq API key", "Gemini": "Gemini API key", "Claude": "Claude API key"}[provider]
    api_key = st.text_input(api_label, type="password", help="Used for this session only; enter your own key.")
    st.caption(f"Research text is sent to {provider} to generate the analysis. The key is not saved by this app.")
    if provider == "Groq":
        st.markdown("Get a key at [console.groq.com/keys](https://console.groq.com/keys). Free-tier limits apply.")
    elif provider == "Claude":
        st.markdown("Get an API key at [console.anthropic.com](https://console.anthropic.com/). API usage is billed separately from Claude Pro.")

with st.form("research_form"):
    company = st.text_input("Target company or product", placeholder="e.g., Acme")
    website = st.text_input("Target website", placeholder="https://example.com")
    col1, col2 = st.columns(2)
    with col1:
        competitors = st.text_input("Competitor 1 name (optional)")
        competitor_url = st.text_input("Competitor 1 website (optional)", placeholder="https://competitor.com")
    with col2:
        competitor2 = st.text_input("Competitor 2 name (optional)")
        competitor2_url = st.text_input("Competitor 2 website (optional)", placeholder="https://another-competitor.com")
    submitted = st.form_submit_button("Research and generate report", type="primary")

if submitted:
    normalized_url = clean_url(website)
    if not company.strip() or not normalized_url:
        st.error("Enter a company name and a valid website URL.")
    elif not api_key:
        st.error("Enter your Gemini API key in the sidebar to generate the analysis.")
    else:
        with st.spinner("Reading the company website…"):
            try:
                site = scrape_site(normalized_url)
            except requests.RequestException as exc:
                st.error(f"Could not read that website ({exc}). Check the URL or try a public page that allows access.")
                st.stop()
        source = {"title": site["title"] or company, "url": normalized_url}
        source_list = [source]
        competitor_evidence = []
        output = st.container()
        with output:
            st.subheader("Live output")
            status = st.status("Starting research…", expanded=True)
            live_findings = st.empty()
            live_summaries = []
        status.write("Fetching the target company website…")
        for idx, (name, raw_url) in enumerate([(competitors, competitor_url), (competitor2, competitor2_url)], start=1):
            name = name.strip()
            normalized_comp_url = clean_url(raw_url) if raw_url.strip() else ""
            if raw_url.strip() and not normalized_comp_url:
                st.warning(f"Competitor {idx} website URL is invalid; skipping it.")
                continue
            if normalized_comp_url:
                try:
                    comp_site = scrape_site(normalized_comp_url)
                    comp_source_id = f"S{len(source_list) + 1}"
                    source_list.append({"title": comp_site["title"] or name or normalized_comp_url, "url": normalized_comp_url})
                    competitor_evidence.append(f"Competitor {name or comp_site['title']} [{comp_source_id}] — {normalized_comp_url}\nPage title: {comp_site['title']}\nDescription: {comp_site['description']}\nPage text: {comp_site['text'][:5000]}")
                    status.write(f"Read competitor {name or comp_site['title']}: {len(comp_site['text'])} characters gathered from {normalized_comp_url}")
                    live_summaries.append(f"**{name or comp_site['title']} — preliminary page extract:** {comp_site['description'] or comp_site['text'][:700]}")
                    live_findings.markdown("\n\n".join(live_summaries))
                except requests.RequestException as exc:
                    st.warning(f"Could not read competitor {name or normalized_comp_url}: {exc}")
                    status.write(f"Competitor site blocked or unavailable: {name or normalized_comp_url}; will rely on searchable public sources where possible.")
            elif name:
                competitor_evidence.append(f"Competitor name supplied without website: {name}. No source evidence available.")
        names = [n.strip() for n in [competitors, competitor2] if n.strip()]
        competitor_context = "\n\n".join(competitor_evidence) or "No competitor website evidence supplied."
        status.write("Target site read. Starting focused searches across company and competitor topics…")
        def update_search(message, findings):
            status.write(message)
            recent = findings[-4:]
            if recent:
                live_findings.markdown("\n\n".join(live_summaries + ["**Recent search leads (preliminary):**"] + [f"- {x[:550]}" for x in recent]))
        search_findings = deep_research([company.strip()] + names, source_list, max_pages=4, on_update=update_search)
        status.write(f"Search complete: {len(search_findings)} leads collected across {len(source_list)} sources.")
        search_context = "\n".join(search_findings[:20])[:10000]
        meta_ads_links = [f"https://www.facebook.com/ads/library/?active_status=all&ad_type=ALL&country=IN&q={quote_plus(n)}" for n in [company.strip()] + names]
        prompt = f'''You are a careful marketing strategist and go-to-market analyst. Build a decision-useful marketing audit from evidence, not a generic SWOT. Do not invent facts, prices, customer views, campaign performance, or market size. Mark unknowns explicitly. Separate direct company claims, third-party evidence, and hypotheses; cite supplied source IDs such as [S1]. Search snippets are leads, not verified facts. Return valid JSON only with keys executive_summary (string), market_and_category (string: category context, demand drivers, market structure and limits of available evidence), segments_and_jobs (string: buyer, user, influencer, needs and buying triggers), target_icp (string), value_proposition (string), brand_analysis (string covering promise, personality, proof, trust and consistency), positioning (string covering frame of reference, points of parity, differentiation and alternatives), product_and_service (string: portfolio, packaging, service experience and gaps), pricing_analysis (string: model, transparency, affordability and evidence gaps), channels_and_distribution (string: acquisition, sales, access and delivery channels), customer_journey (string: awareness through consideration, conversion, onboarding, service, repeat and referral; identify friction), advertising_analysis (string: observable channels, creative themes, offers, calls to action, Meta Ad Library observations only if supported, and evidence gaps), retention_and_growth (string: cross-sell, repeat, referral and lifecycle opportunities), measurement_plan (array of objects with objective, metric, definition, cadence), swot (object with strengths, weaknesses, opportunities, threats arrays), competitor_matrix (array of objects with company, pricing, differentiator, target_segment, evidence_status), gtm_recommendations (array of objects with issue, evidence, recommendation, steps, expected_impact, metric_to_track, timeframe, confidence), and evidence_gaps (array of strings). Prioritize the 3-5 highest impact practical fixes. Avoid recommending metrics without definitions or attribution caveats. Compare target against competitors: {names or ['No competitors supplied']}. Do not imply ad performance access.

Target company: {company}
Source [S1]: {source['url']}
Page title: {site['title']}
Meta description: {site['description']}
Page text:
{site['text'][:10000]}

Competitor evidence:
{competitor_context}

        Research findings compiled from separate source batches:
        {search_context}
'''
        with st.spinner("Generating the tear-down…"):
            try:
                status.write("Compiling preliminary findings into the full marketing report…")
                report = call_model(provider, api_key, prompt)
                st.session_state["report"] = report
                st.session_state["company"] = company.strip()
                st.session_state["sources"] = source_list
                st.session_state["meta_ads_links"] = meta_ads_links
                status.update(label="Research complete — report ready", state="complete", expanded=False)
            except requests.HTTPError as exc:
                detail = exc.response.text[:500] if exc.response is not None else str(exc)
                st.error(f"{provider} returned HTTP {exc.response.status_code if exc.response is not None else 'error'}: {detail}")
            except (requests.RequestException, RuntimeError, KeyError, IndexError, json.JSONDecodeError) as exc:
                st.error(f"Report generation failed: {exc}")

if "report" in st.session_state:
    report = st.session_state["report"]
    company = st.session_state["company"]
    sources = st.session_state["sources"]
    tabs = st.tabs(["Executive summary", "Marketing strategy", "Brand & advertising", "SWOT", "Competitors & actions", "Evidence"])
    with tabs[0]:
        st.write(report.get("executive_summary", ""))
        st.subheader("Target customer")
        st.write(report.get("target_icp", ""))
    with tabs[1]:
        for heading, key in [("Market and category", "market_and_category"), ("Segments and customer jobs", "segments_and_jobs"), ("Value proposition", "value_proposition"), ("Product and service", "product_and_service"), ("Pricing", "pricing_analysis"), ("Channels and distribution", "channels_and_distribution"), ("Customer journey", "customer_journey"), ("Retention and growth", "retention_and_growth")]:
            st.subheader(heading)
            st.write(report.get(key, "Not established from available evidence."))
        st.subheader("Measurement plan")
        if report.get("measurement_plan"):
            st.dataframe(report["measurement_plan"], use_container_width=True, hide_index=True)
        else:
            st.write("Not established from available evidence.")
    with tabs[2]:
        st.subheader("Brand")
        st.write(report.get("brand_analysis", ""))
        st.subheader("Positioning")
        st.write(report.get("positioning", ""))
        st.subheader("Advertising")
        st.write(report.get("advertising_analysis", ""))
        st.caption("Open Meta Ads Library to review public ads. This app cannot see spend, targeting, or performance data.")
        for index, ad_link in enumerate(st.session_state.get("meta_ads_links", [])):
            label = [company] + [x.strip() for x in [st.session_state.get("competitor1", ""), st.session_state.get("competitor2", "")] if x.strip()]
            st.markdown(f"- [Meta Ads Library search {index + 1}]({ad_link})")
    with tabs[3]:
        swot = report.get("swot", {})
        cols = st.columns(2)
        for i, key in enumerate(["strengths", "weaknesses", "opportunities", "threats"]):
            with cols[i % 2]:
                st.markdown(f"#### {key.title()}")
                for item in swot.get(key, []):
                    st.markdown(f"- {item}")
    with tabs[4]:
        st.subheader("Competitor comparison")
        matrix = report.get("competitor_matrix", [])
        if matrix:
            st.dataframe(matrix, use_container_width=True, hide_index=True)
        st.subheader("Recommended actions")
        for item in report.get("gtm_recommendations", []):
            if isinstance(item, dict):
                st.markdown(f"#### {item.get('issue', item.get('recommendation', 'Opportunity'))}")
                if item.get("evidence"):
                    st.markdown(f"**Evidence:** {item['evidence']}")
                st.markdown(f"**Recommended fix:** {item.get('recommendation', '')}")
                if item.get("steps"):
                    steps = item["steps"]
                    st.markdown("**Steps:** " + ("; ".join(steps) if isinstance(steps, list) else str(steps)))
                if item.get("expected_impact"):
                    st.markdown(f"**Expected impact:** {item['expected_impact']}")
                if item.get("metric_to_track"):
                    st.markdown(f"**Measure:** {item['metric_to_track']}")
                st.caption(f"Timeframe: {item.get('timeframe', 'not stated')} · Confidence: {item.get('confidence', 'not stated')}")
            else:
                st.markdown(f"- {item}")
    with tabs[5]:
        st.markdown("Research runs focused searches across services, pricing, customer feedback, brand positioning, advertising, news, expansion, hiring, partnerships, and case studies. It opens accessible result pages, but cannot crawl the whole internet or access private/social-platform data or Meta ad performance.")
        st.markdown("#### Evidence gaps")
        for gap in report.get("evidence_gaps", []):
            st.markdown(f"- {gap}")
        st.markdown("#### Sources")
        for source in sources:
            st.markdown(f"- [{source['title']}]({source['url']})")
    st.download_button("Download report as Markdown", report_markdown(company, report, sources), file_name=f"{re.sub(r'[^a-zA-Z0-9]+', '-', company.lower()).strip('-')}-gtm-teardown.md", mime="text/markdown")
