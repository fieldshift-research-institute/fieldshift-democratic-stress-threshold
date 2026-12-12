"""Render the Water Staircase proof-first module and bind its inputs to owner review."""
from .components import link, page_head, preview_mark, section
from .sanitize import esc
from .util import ROOT, read_json, sha256_bytes, sha256_obj

DIRECTORY = ROOT / "lab" / "water-staircase-proof-first"
TOOL = "FSRI-TOOL-WATER-STAIRCASE-PROOF-FIRST"
BASE = "laboratory/water-staircase-proof-first"
PARENT_MODULE = "FSRI-LAB-WATER-STAIRCASE"  # FSRI-B46: a deepening, not a module of its own
ANCHOR = "water-staircase-proof-first"
FILES = ("PhaseHistory.lean", "InformationLoss.lean", "README.md", "physics_checks.py", "results.json")


def content_digest():
    return sha256_obj({name: sha256_bytes((DIRECTORY / name).read_bytes())
                       for name in ("module.json", *FILES)})


def render(ctx, decision, main_tool_visible, practical_value):
    content = read_json(DIRECTORY / "module.json")
    title = ctx.bi(content["title"])
    lead = ctx.bi(content["lead"])
    crumbs = [(ctx.t["nav"]["home"], ctx.page_url("index")),
              (ctx.t["pages"]["laboratory"]["title"], ctx.page_url("laboratory/index"))]
    body = [page_head(ctx, title, lead, crumbs)]
    if decision.preview_only:
        body.append(f'<p class="meta">{preview_mark(ctx, decision)}</p>')
    for index, item in enumerate(content["sections"]):
        paragraphs = "".join(f"<p>{esc(text)}</p>" for text in ctx.bi(item["paragraphs"]))
        if item["id"] == "history":
            table = content["table"]
            heads = "".join(f'<th scope="col">{esc(col)}</th>' for col in ctx.bi(table["columns"]))
            rows = "".join(f'<tr><th scope="row">{esc(trace)}</th><td>{esc(answer)}</td></tr>'
                           for trace, answer in ctx.bi(table["rows"]))
            paragraphs += (f'<div class="table-wrap"><table><caption>{esc(ctx.bi(table["heading"]))}</caption>'
                           f"<thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table></div>")
        body.append(section(item["id"], ctx.bi(item["heading"]), paragraphs))
        if index == 0:  # FSRI-B35: practical value is the second section on every tool page
            body.append(practical_value)
    sources = [link(ctx, item["url"], item["label"]) for item in content["sources"]]
    if main_tool_visible:
        label = "Water Staircase Lab: normalformerna" if ctx.lang == "sv" else "Water Staircase Lab: normal forms"
        sources.append(link(ctx, ctx.page_url("laboratory/water-staircase"), label))
    sources.extend(link(ctx, f"{BASE}/{name}", name) for name in FILES)
    source_list = "".join(f"<li>{item}</li>" for item in sources)
    body.append(section("sources", ctx.bi(content["sources_heading"]), f'<ul class="stack">{source_list}</ul>'))
    return title, lead, "".join(body)
