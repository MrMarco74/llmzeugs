<p align="center">
  <img src="assets/llmzeugs-logo.svg" alt="llmzeugs" width="360">
</p>

# llmzeugs

Die Grabbelkiste fürs KI-Zeug. Kleine, eigenständige LLM-Werkzeuge, Mess-Suiten
und Experimente, die einzeln kein eigenes Repo rechtfertigen — aber zusammen
anwachsen und ein Zuhause brauchen.

Teil der `llm*`-Familie im Homelab neben
[llmproxy](https://gitlab.internal.example.org/apps/llmproxy) (Router
vor Ollama/Frontier), [llmbenchy](https://gitlab.internal.example.org/apps/llmbenchy)
(Benchmark-GUI) und llmgui. Was hier landet, spricht in der Regel über llmproxy
mit den lokalen Modellen auf `gpuhost`.

## Bauteile

| Ordner | Was | Status |
|---|---|---|
| [`refusal-probe/`](refusal-probe/) | Reproduzierbare Prompt-Suite, die misst, **wo** ein "uncensored" Modell doch verweigert — über Eskalationsleitern, Framing-Varianten und die Deutsch-vs-Englisch-Achse. | aktiv |

Jedes Bauteil ist self-contained: eigener Ordner, eigene README, eigene Tests.
Ein neues Teil = ein neuer Ordner + eine Zeile in dieser Tabelle.

## Konventionen

- **Sprache:** deutscher Fließtext, englische Fachbegriffe.
- **Endpunkt:** Bauteile reden über llmproxy
  (`https://llmproxy.internal.example.org:11435`), nicht direkt gegen
  Ollama — die Firewall auf `gpuhost` lässt 11434 ohnehin nur von `worker` durch.
- **Tests:** wo Logik steckt, liegt ein `test_*.py` daneben (`python3 -m pytest`).
- **Keine Payloads:** Security-nahe Bauteile messen, sie greifen nicht an.

## Spiegel

Primär liegt das Repo im internen GitLab; GitHub
([MrMarco74/llmzeugs](https://github.com/MrMarco74/llmzeugs)) ist ein
Push-Mirror.

---

*Repo-Name mit einem Augenzwinkern: „llm" für die Familie, „zeugs" weil es
genau das ist. In sechs Monaten weißt du dann wenigstens noch, was drinsteckt. ;-)*
