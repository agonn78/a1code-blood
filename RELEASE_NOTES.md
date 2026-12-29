## a1code v0.1.4-hotfix

> **Important** : Blood 0.0.26 évolue vite (`0.x`, sans compatibilité descendante avant `1.0`). Ne pas utiliser en production ; gardez vos endpoints distants en `https://`.

### Nouveautés de cette version

- **Migration Blood 0.0.26** ([PR #15](https://github.com/agonn78/a1code-blood/pull/15)) — toolchain et CI épinglées sur Blood `0.0.26`, `package.blood`/`package.lock` (`terminal` et `ui.tokens` en dépendances directes), rewrite `tui.Color` → `ui.tokens.PackedColor` et `terminal.ColorDepth` → `std.sys.ColorDepth`, adaptation à la viewness des boucles `for`, suppression des BOM UTF-8 (`runtime_compiler.blood`, `runtime_compiler_tests.blood`).
- **Correctifs SSE, Thoughts, observateur sous-agents, timers & conclusion finale** ([PR #16](https://github.com/agonn78/a1code-blood/pull/16)) — transport/parsing SSE fiabilisé (F1–F10 : file FIFO ordonnée `PullQueued`, rejet des flux vides/*reasoning-only*, `finish_reason` + validation `[DONE]`/EOF, `"error": null` ignoré, `cap_tail_utf8`, idle timeout 60 s avec fermeture propre, framing SSE multi-lignes/BOM/CRLF/CR borné à 1 Mio, annulation mono-thread, `chat_reply_streaming` unifié, `Accept: text/event-stream`, `usage.total_tokens` seul, `extract_text_tool_calls` durci), boucle agent et journalisation (progress des outils limité aux sous-agents, `DeltaSink.thinking_end()`, conclusion finale garantie sur `budget`/`boucle`, parité `.a1code/segments`), et TUI (chronos Thoughts, pause Échap, notices `"arrêt :"` persistantes, livraison fiable inbox 256, cache transcript immuable, finitions prompt `> ` et troncature).

### Installation

Binaire Linux x86_64 auto-extractible, compressé au maximum (`sh` et `xz` requis, décompressé au premier lancement dans `~/.cache/a1code`) :

```sh
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.4-hotfix/a1code
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.4-hotfix/SHA256SUMS.txt
sha256sum -c --ignore-missing SHA256SUMS.txt
chmod +x a1code
./a1code --version
```

Sans `xz` ou sans cache inscriptible : prendre `a1code-v0.1.4-hotfix-linux-x86_64-unpacked.tar.gz`.

### Détails complets

Voir [CHANGELOG.md](https://github.com/agonn78/a1code-blood/blob/v0.1.4-hotfix/CHANGELOG.md).
