## a1code v0.1.4-update

> **Important** : Blood 0.0.26 évolue vite (`0.x`, sans compatibilité descendante avant `1.0`). Ne pas utiliser en production ; gardez vos endpoints distants en `https://`.

### Nouveautés de cette version

- **Streaming live des événements d'outils & timeline entrelacée** ([PR #18](https://github.com/agonn78/a1code-blood/pull/18)) — service `a1code.agent.EventSink` (`NullEventSink`, `RecordingEventSink`) + `emit_live(...)` émettant au fil de l'eau les lots séquentiels `task` dans l'agent et le pont runtime (`src/agent.blood`, `src/runtime_bridge.blood`, `NullEventSink` interne dans `run_subagent_turn` sans fuite d'outils enfants vers le parent), et côté TUI `Msg.TurnEvent { event }` + `TuiEventSink` (`sink.send` fiable/FIFO), état live isolé (`live_state`, `live_pending` borné à 64, `cache_turn_rows` séparé avec `live_compaction_base`), nettoyage symétrique `reset_live_turn`, promotion sans doublon de `app.live`, affichage des outils en cours (`ToolPending`, appariés par `call_id`, visibles même en mode compact), repli sous-agent live dans `find_subagent_summary`, et correctifs de `.GroupHead` (troncature préservant `✓`/`✗` et ` · ctrl+o`, ajout de `(+N)` au-delà de 4 catégories).

### Installation

Binaire Linux x86_64 auto-extractible, compressé au maximum (`sh` et `xz` requis, décompressé au premier lancement dans `~/.cache/a1code`) :

```sh
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.4-update/a1code
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.4-update/SHA256SUMS.txt
sha256sum -c --ignore-missing SHA256SUMS.txt
chmod +x a1code
./a1code --version
```

Sans `xz` ou sans cache inscriptible : prendre `a1code-v0.1.4-update-linux-x86_64-unpacked.tar.gz`.

### Détails complets

Voir [CHANGELOG.md](https://github.com/agonn78/a1code-blood/blob/v0.1.4-update/CHANGELOG.md).
