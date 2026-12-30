## a1code v0.1.5

> **Important** : Blood 0.0.26 évolue vite (`0.x`, sans compatibilité descendante avant `1.0`). Ne pas utiliser en production ; gardez vos endpoints distants en `https://`.

### Nouveautés de cette version

- **TUI & streaming live Code Mode** — [PR #20](https://github.com/agonn78/a1code-blood/pull/20) : streaming live des sous-outils `SubTool*` pendant la VM `execute` (`sub_tool_event_of`, `SubToolEventSink`, `bridge_call_live` / `BridgeJsHostLive`, boucle post-VM en `emit` sans doublon) ; [PR #21](https://github.com/agonn78/a1code-blood/pull/21) : accueil épuré (mini-scorpion corail 4 lignes, bordures `#555555`, footer sans pilules sur l'accueil), retrait des séparateurs `───` du transcript, cartes d'outils individuelles 2 lignes (verbes français, résumés exacts, cartes diff, aperçu déplié borné, zones cliquables, plafond 20 cartes, `tools/tui_smoke.py` mis à jour), et conservation du streaming live `SubTool*`.
- **Sécurité, policy, sandbox & secrets** — [PR #23](https://github.com/agonn78/a1code-blood/pull/23) : durcissement `policy` (chemins sensibles, alias, options dangereuses `bash_readonly_proof`, dépliage des wrappers `bash`) ; [PR #25](https://github.com/agonn78/a1code-blood/pull/25) : module `secrets.blood` (masquage des secrets) et validation des bases d'API (garde URL loopback) ; [PR #26](https://github.com/agonn78/a1code-blood/pull/26) : durcissement `bwrap`, masquage des secrets du `$HOME`, métadonnées workspace en lecture seule et verrouillage `git` (`GIT_ALLOW_PROTOCOL=none`).
- **Résilience HTTP, stockage & budget** — [PR #22](https://github.com/agonn78/a1code-blood/pull/22) : lecture tolérante du store, réparation de fin de ligne, registre `usage.jsonl` et option `--max-cost` ; [PR #24](https://github.com/agonn78/a1code-blood/pull/24) : résilience HTTP (`Retry-After-ms`, extraction JSON d'erreurs, arrêt immédiat sur quota, repli unique HTTP 400 sans `reasoning`) ; [PR #34](https://github.com/agonn78/a1code-blood/pull/34) : `cache_control` éphémère (branché sur `supports_prompt_cache_key`), délais de connexion courts (`2 500/5 000/10 000 ms`) et `StreamGuard` ; [PR #39](https://github.com/agonn78/a1code-blood/pull/39) : `question_form.blood` (formulaire multi-questions 1–4 questions, multi-select, notes, champ libre « Autre », revue) et `cost_guard.blood` (plafond budgétaire interactif), clés TOML rétrocompatibles `cost_limit_usd` et `next_steps`.
- **Agent, mémoire, skills, compaction & `/side`** — [PR #27](https://github.com/agonn78/a1code-blood/pull/27) : mémoire persistante Markdown `memory.blood` plafonnée à 16 Ko injectée au prompt système ; [PR #29](https://github.com/agonn78/a1code-blood/pull/29) : `activate_skill`, `.agents/skills`, `allowed-tools`, mentions `@"a b.txt"` et `@skill:<nom>`, `extract_tool_preamble`, `fair_share_budgets` et verdicts hooks durcis ; [PR #35](https://github.com/agonn78/a1code-blood/pull/35) : `roles.blood` (rôles d'agents Markdown, `load_agent_roles`) et `file_locks.blood` (verrous de fichiers) ; [PR #37](https://github.com/agonn78/a1code-blood/pull/37) : `next_steps.blood` (suggestion d'action suivante désactivable) et `volatile_context` séparé du préfixe système stable ; [PR #41](https://github.com/agonn78/a1code-blood/pull/41) : `side_qa.blood` (snapshot `/side` lecture seule borné) et état de compaction enrichi (seuil 85 %, garde anti-rafale).
- **Outils, journal de changements, MCP/LSP & images** — [PR #30](https://github.com/agonn78/a1code-blood/pull/30) : `patch_file.blood` (patch unified diff transactionnel) et `ReadGuard` sur `glob`/`grep` ; [PR #31](https://github.com/agonn78/a1code-blood/pull/31) : `changes.blood` (journal conflit-safe par hash, `undone.json`) et `sanitize_title` dans `store.blood` ; [PR #32](https://github.com/agonn78/a1code-blood/pull/32) : dimensions PNG/GIF/JPEG, redimensionnement, aperçu ANSI et gestion des chemins d'images déposés ; [PR #36](https://github.com/agonn78/a1code-blood/pull/36) : `mcp_lsp_helpers.blood` (helpers MCP directs `stdio_rpc` et diagnostics LSP multi-serveurs `lsp_begin`/`lsp_exchange`).
- **CLI, revue, diagrammes, mise à jour & saisie** — [PR #28](https://github.com/agonn78/a1code-blood/pull/28) : mode `ask --stream-json` et sous-commande `a1code review` typée (`review_core.blood`) ; [PR #33](https://github.com/agonn78/a1code-blood/pull/33) : `update.blood` (vérification semver/SHA-256) et sous-commande `update --check` ; [PR #38](https://github.com/agonn78/a1code-blood/pull/38) : `tui_input.blood` (repli des longs collages, stash de brouillon et recherche dans l'historique) ; [PR #40](https://github.com/agonn78/a1code-blood/pull/40) : `mermaid_render.blood` (rendu Mermaid ASCII), `diff_viewer.blood` (visionneuse de diff unifié / côte à côte) et sous-commandes CLI `diff-view` / `render-diagram`.

### Installation

Binaire Linux x86_64 auto-extractible, compressé au maximum (`sh` et `xz` requis, décompressé au premier lancement dans `~/.cache/a1code`) :

```sh
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.5/a1code
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.5/SHA256SUMS.txt
sha256sum -c --ignore-missing SHA256SUMS.txt
chmod +x a1code
./a1code --version
```

Sans `xz` ou sans cache inscriptible : prendre `a1code-v0.1.5-linux-x86_64-unpacked.tar.gz`.

### Détails complets

Voir [CHANGELOG.md](https://github.com/agonn78/a1code-blood/blob/v0.1.5/CHANGELOG.md).
