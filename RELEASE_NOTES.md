## a1code v0.1.0 (pre-alpha)

> **Pré-alpha** : Blood est en pré-alpha (`0.0.22`, sans compatibilité descendante avant `1.0`). Ne pas utiliser en production ; gardez vos endpoints distants en `https://`.

Première release **0.1.0 pre-alpha** d'**a1code**, un harness d'agent de code minimaliste écrit en Blood pur.

### Nouveautés principales

- **TUI minimaliste façon `typ0`** : header 1 ligne (`Ø v0.1.0`), prompts utilisateur avec rail `┃ ` sur fond `#262626`, groupes d'outils en arbre (`● / ├ / └`), composer nu sans boîte, **menu unique** entre deux lignes `───` (`/`, `Ctrl+P`, `/connect`, `/models`, `/sessions`), approbations/questions inline, barre de statut 1 ligne avec `cache XX% · ctx YY%`, `tick_ms: 500`, cache unique de rangées.
- **Cache hit & prompt caching** : propagation de `cached_tokens` de SSE jusqu'à la barre de statut, préfixe système figé par session (`cached_system_prompt`), regroupement des `ToolRequested` consécutifs dans un seul message `assistant.tool_calls`.
- **Fiabilité & sécurité** : correction de la boucle infinie de compaction, protection contre les messages `tool` orphelins, durcissement `job_kill`/`scan_jobs`, écriture atomique de `auth.toml`, filtrage env élargi (`*_TOKEN`, `*_SECRET`, `*_PASSWORD`, `SSH_AUTH_SOCK`), `policy.is_sensitive` insensible à la casse, `read_file` avec `offset`/`limit`.
- **Performance & binaire allégé** : `store.append_batch` en une lecture, `prune_tool_results` en une passe, append SSE en place, suppression des dépendances `pkg/toml` et `pkg/fuzzy`, extraction hors de `run_turn` pour réduire la monomorphisation, script `tools/build-slim.sh` (option `--pack` `xz -9e`).

### Installation rapide

```sh
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.0/a1code-v0.1.0-linux-x86_64.tar.gz
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.0/SHA256SUMS.txt
sha256sum -c SHA256SUMS.txt
tar -xzf a1code-v0.1.0-linux-x86_64.tar.gz
./a1code --version
```

### Détails complets

Voir [CHANGELOG.md](https://github.com/agonn78/a1code-blood/blob/v0.1.0/CHANGELOG.md).
