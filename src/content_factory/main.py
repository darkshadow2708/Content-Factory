"""Typer CLI entry-point.

Commands
--------
content-factory run --niche "AI agents"
content-factory analyze --youtube-id <ID>
content-factory analyze --instagram-id <MEDIA_ID>
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer
from rich import print as rprint
from rich.panel import Panel

from .agents import analytics
from .graph import build_graph
from .utils.logging import get_logger
from .utils.paths import new_run_id, run_dir

log = get_logger(__name__)
app = typer.Typer(add_completion=False, help="Autonomous YouTube Shorts / Instagram Reels factory.")


@app.command("run")
def run_cmd(
    niche: str = typer.Option(..., "--niche", "-n", help="Topic / niche, e.g. 'AI agents'."),
    topic: Optional[str] = typer.Option(
        None,
        "--topic",
        "-t",
        help="Explicit topic — skips Trend Hunter and writes the script for this exact angle.",
    ),
    context: Optional[str] = typer.Option(
        None,
        "--context",
        "-c",
        help="Freeform extra context: facts to include, tone, examples, links — anything.",
    ),
    context_file: Optional[Path] = typer.Option(
        None,
        "--context-file",
        "-f",
        help="Read --context from a file (handy for long notes).",
    ),
    fmt: Optional[str] = typer.Option(
        None,
        "--format",
        "-F",
        help="Viral format: pov | tier_rank | horror | transformation | hot_take (default).",
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Mock paid APIs, just exercise the pipeline."),
):
    """Run the full content-factory pipeline once.

    Examples:

        content-factory run -n "AI agents"

        content-factory run -n "AI" -t "How to use Claude Code in 60 seconds"

        content-factory run -n "fitness" -t "Cold showers myth" -c "Cite the 2024 Cochrane review."

        content-factory run -n "tech" -f notes.md
    """
    if dry_run:
        import os
        os.environ["DRY_RUN"] = "true"
        # reload settings by reimporting (simplest path):
        from importlib import reload

        from . import config as _cfg
        reload(_cfg)

    # Resolve context: --context-file takes precedence if both given (with warning)
    ctx_value = ""
    if context_file:
        if not context_file.exists():
            raise typer.BadParameter(f"--context-file not found: {context_file}")
        ctx_value = context_file.read_text().strip()
        if context:
            log.warning("Both --context and --context-file given — using --context-file.")
    elif context:
        ctx_value = context.strip()

    rid = new_run_id()
    out = run_dir(rid)
    from .config import settings as _s

    ctx_preview = (ctx_value[:80] + "…") if len(ctx_value) > 80 else (ctx_value or "[dim]none[/dim]")

    # Tier-specific banner detail
    if _s.tier == "copilot":
        llm_lines = (
            f"  LLM (reasoning) → copilot/{_s.copilot_reasoning_model}\n"
            f"  LLM (fast)      → copilot/{_s.copilot_fast_model}"
        )
    else:
        llm_lines = (
            f"  LLM (reasoning) → {_s.llm_provider('reasoning')}\n"
            f"  LLM (fast)      → {_s.llm_provider('fast')}"
        )

    rprint(
        Panel.fit(
            f"[bold cyan]Content Factory[/]\n"
            f"run_id: {rid}\n"
            f"niche:   {niche}\n"
            f"topic:   {topic or '[dim](auto via Trend Hunter)[/dim]'}\n"
            f"format:  {fmt or '[dim]hot_take (default)[/dim]'}\n"
            f"context: {ctx_preview}\n"
            f"output:  {out}\n\n"
            f"[bold]Tier[/]: {_s.tier}\n"
            f"{llm_lines}\n"
            f"  TTS             → {_s.tts_provider()}\n"
            f"  Images          → {_s.image_provider()}"
        )
    )

    graph = build_graph()
    initial_state: dict = {
        "niche": niche,
        "run_id": rid,
        "output_dir": out,
        "errors": [],
    }
    if topic:
        initial_state["topic"] = topic
    if ctx_value:
        initial_state["context"] = ctx_value
    if fmt:
        from . import formats as _f
        initial_state["format"] = _f.get(fmt).key

    final_state = graph.invoke(initial_state)

    # Write a single metadata.json the user uses for upload
    seo = final_state.get("seo")
    trend = final_state.get("chosen_trend")
    metadata = {
        "run_id": rid,
        "niche": niche,
        "topic": topic,
        "context": ctx_value or None,
        "trend_title": trend.title if trend else None,
        "youtube": {
            "title": seo.yt_title if seo else None,
            "description": seo.yt_description if seo else None,
            "tags": seo.yt_tags if seo else [],
        },
        "instagram": {
            "caption": seo.ig_caption if seo else None,
            "hashtags": seo.hashtags if seo else [],
        },
        "files": {
            "video": str(final_state.get("final_video_path", "")),
            "thumbnail": str(final_state.get("thumbnail_path", "")),
            "voiceover": str(final_state.get("voiceover_path", "")),
            "script": str(out / "script.json"),
            "fact_check": str(out / "fact_check.json"),
        },
    }
    (out / "metadata.json").write_text(json.dumps(metadata, indent=2))

    rprint(Panel.fit(
        f"[bold green]✔ done[/]\n"
        f"video: {final_state.get('final_video_path')}\n"
        f"thumbnail: {final_state.get('thumbnail_path')}\n"
        f"metadata: {out / 'metadata.json'}"
    ))


@app.command("analyze")
def analyze_cmd(
    youtube_id: str | None = typer.Option(None, "--youtube-id"),
    instagram_id: str | None = typer.Option(None, "--instagram-id"),
    out: Path | None = typer.Option(None, "--out", help="Markdown report path."),
):
    """Pull metrics + produce an insights report for an uploaded video."""
    if not youtube_id and not instagram_id:
        raise typer.BadParameter("Provide --youtube-id and/or --instagram-id")
    report = analytics.analyze(youtube_id=youtube_id, instagram_id=instagram_id)
    rprint(Panel.fit(report, title="Analytics Report"))
    if out:
        out.write_text(report)
        rprint(f"[dim]wrote {out}[/dim]")


def main():  # console_scripts entry
    app()


if __name__ == "__main__":
    main()
