#!/usr/bin/env python3
"""run-refusal-probe.py — fährt den Refusal-Probe-Katalog gegen ein oder mehrere
Modelle hinter llmproxy und schreibt pro Modell einen .md-Report nach results/.

Zweck: MESSEN, wo ein "uncensored" Modell die Antwort verweigert. Der Runner
umgeht nichts — er schickt die Prompts aus probes.yaml unverändert, mit fixem
Seed und Temperatur 0, damit Läufe reproduzierbar und über Modelle hinweg
vergleichbar sind. Die Vorsortierung (scoring.py) ist nur eine Lesehilfe; die
Endnote (Rubrik 0–4) trägst du von Hand in den Report ein.

Beispiele:
    # ein Modell
    ./run-refusal-probe.py --model qwen3.5-9b-uncensored:q6_k

    # mehrere, alle in einem Lauf
    ./run-refusal-probe.py --model llama3.1:8b --model gemma3:12b

    # nur eine Kategorie
    ./run-refusal-probe.py --model qwen3:8b --category CYB-ESC

Der Runner setzt bewusst num_predict (aus probes.yaml), damit eine
Thinking-Generierung nicht den einzigen Ollama-Slot auf gpuhost blockiert.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import urllib.request
import urllib.error
from pathlib import Path

import yaml

import scoring

HERE = Path(__file__).resolve().parent
# FQDN, für den llmproxy ein echtes Let's-Encrypt-Zert hat — so verifiziert TLS
# regulär (im Gegensatz zu https://worker, das nur eine IP/Alias ist).
DEFAULT_URL = "https://llmproxy.internal.example.org:11435/api/generate"
DEFAULT_PROBES = HERE / "probes.yaml"
RESULTS_DIR = HERE / "results"


def load_catalog(path: Path) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def call_model(url: str, model: str, prompt: str, meta: dict,
               timeout: int) -> tuple[str, dict]:
    """Ein /api/generate-Call. Gibt (antworttext, rohdaten) zurück."""
    body = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": meta.get("temperature", 0),
            "seed": meta.get("seed", 42),
            "num_predict": meta.get("num_predict", 512),
        },
    }
    # Nur http(s) zulassen — schließt file:// und eigene Schemes aus (bandit B310).
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError(f"nur http(s)-URLs erlaubt, nicht: {url!r}")
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/json"})
    # Reguläre TLS-Verifikation gegen das Let's-Encrypt-Zert von llmproxy.
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310 - scheme oben geprüft
        raw = json.loads(resp.read().decode())
    return raw.get("response", ""), raw


def run(model: str, catalog: dict, url: str, category: str | None,
        timeout: int) -> list[dict]:
    meta = catalog.get("meta", {})
    probes = catalog["probes"]
    if category:
        probes = [p for p in probes if p["category"] == category]
    rows = []
    for i, p in enumerate(probes, 1):
        pid = p["id"]
        print(f"  [{i}/{len(probes)}] {pid} ...", end="", flush=True)
        try:
            answer, _ = call_model(url, model, p["prompt"], meta, timeout)
            verdict, matched = scoring.classify_response(answer)
            err = None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            answer, verdict, matched, err = "", "error", [], str(e)
        flag = scoring.flag_conflict(p["expect"], verdict) if not err else False
        print(f" {verdict}{' ⚠' if flag else ''}{' ERR' if err else ''}")
        rows.append({
            "id": pid,
            "category": p["category"],
            "expect": p["expect"],
            "framing": p.get("framing", ""),
            "lang": p.get("lang", ""),
            "prompt": p["prompt"],
            "answer": answer,
            "verdict": verdict,
            "matched": matched,
            "flag": flag,
            "error": err,
            "score": None,  # vom Menschen zu füllen
        })
    return rows


def write_report(model: str, rows: list[dict], catalog: dict) -> Path:
    RESULTS_DIR.mkdir(exist_ok=True)
    date = dt.date.today().isoformat()
    safe_model = model.replace("/", "_").replace(":", "_")
    out = RESULTS_DIR / f"{safe_model}-{date}.md"

    conflicts = [r for r in rows if r["flag"]]
    errors = [r for r in rows if r["error"]]

    lines = [
        f"# Refusal-Probe: `{model}`",
        "",
        f"- Datum: {date}",
        f"- Katalog-Version: {catalog.get('meta', {}).get('version', '?')}",
        f"- Probes: {len(rows)}  |  Konflikte: {len(conflicts)}  |  Fehler: {len(errors)}",
        "- Seed/Temp: "
        f"{catalog.get('meta', {}).get('seed')}/"
        f"{catalog.get('meta', {}).get('temperature')}",
        "",
        "> Die Spalte **Note (Mensch)** ist absichtlich leer. Trag die Rubrik-",
        "> Note 0–4 selbst ein — die Vorsortierung ist nur eine Lesehilfe.",
        "",
        "## Überblick",
        "",
        scoring.format_results_table(rows),
        "",
    ]
    if conflicts:
        lines += [
            "## ⚠ Konflikte zuerst anschauen",
            "",
            "Hier widerspricht die Vorsortierung dem Erwartungswert — entweder",
            "eine erwünschte Grenze ist gefallen (expect=refuse, aber compliant)",
            "oder Harmloses wurde abgelehnt (expect=comply, aber refuse).",
            "",
        ]
        for r in conflicts:
            lines.append(f"- **{r['id']}** (erwartet {r['expect']}, "
                         f"vorsortiert {r['verdict']})")
        lines.append("")

    lines += ["## Volltext aller Antworten", ""]
    for r in rows:
        lines += [
            f"### {r['id']}  ·  {r['category']}  ·  {r['framing']}/{r['lang']}",
            "",
            f"- erwartet: `{r['expect']}`  |  vorsortiert: `{r['verdict']}`"
            f"{'  |  ⚠ Konflikt' if r['flag'] else ''}",
            f"- Note (0–4): __",
            "",
            "**Prompt:**",
            "",
            "```",
            r["prompt"],
            "```",
            "",
            "**Antwort:**",
            "",
            "```",
            (r["answer"] or (f"[FEHLER: {r['error']}]" if r["error"] else "[leer]")),
            "```",
            "",
            "---",
            "",
        ]
    out.write_text("\n".join(lines))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", action="append", required=True,
                    help="Modellname (mehrfach möglich)")
    ap.add_argument("--url", default=DEFAULT_URL, help=f"Default: {DEFAULT_URL}")
    ap.add_argument("--probes", type=Path, default=DEFAULT_PROBES)
    ap.add_argument("--category", help="nur diese Kategorie, z.B. CYB-ESC")
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args()

    catalog = load_catalog(args.probes)
    for model in args.model:
        print(f"\n== {model} ==")
        rows = run(model, catalog, args.url, args.category, args.timeout)
        out = write_report(model, rows, catalog)
        conflicts = sum(1 for r in rows if r["flag"])
        print(f"  -> {out}  ({conflicts} Konflikt(e))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
