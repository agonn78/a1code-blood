# Changelog

Toutes les modifications notables de **a1code** sont documentées dans ce fichier.
Le format s'inspire de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/).

## [0.1.0] - 2026-12-26 (pre-alpha)

Première version **pre-alpha 0.1.0** : refonte minimaliste de l'interface TUI façon `typ0`, audit complet du moteur agent/HTTP/sécurité, instrumentation du cache hit LLM (`cached_tokens`) et allègement du binaire.

### Interface TUI minimaliste (façon `typ0`)
- Suppression de `src/tui_logo.blood` (logo scorpion ASCII 13 lignes) au profit d'un header 1 ligne (`Ø v0.1.0 · /help pour les commandes`).
- Refonte complète de `src/tui.blood` (10 402 → ~2 850 lignes, −7 400+ lignes nettes) :
  - Palette `blood` de `typ0` (`#000000`, accent `#D70000`, `#D7AFAF`, `#8A8A8A`, règles `#875F5F`, carte prompt `#262626`, sélection `#AF0000`).
  - Prompts utilisateur avec rail gauche `┃ ` sur fond `#262626`.
  - Groupes d'outils en arbre minimal (`● Lu 1 fichier, édité 1 fichier ✓` / `├ …` / `└ …`) avec diffs compacts colorés.
  - Composer nu sans boîte (rail `┃ ` rouge sang, curseur `▏`, multiligne, complétion `Tab` sur `@fichier` et `/commande`).
  - **Menu unique minimaliste** entre deux règles `───` pour `/`, `Ctrl+P`, `/connect`, `/models` et `/sessions`.
  - Approbations et questions inline (sans modale encadrée) : `1–3`, `↑↓ Enter`, `y/a/n`, `Échap`.
  - Barre de statut 1 ligne affichant `<provider/plan> · <modèle>` à gauche et **`cache XX% · ctx YY%`** / notices à droite.
  - `tick_ms` porté de `120 ms` à `500 ms` (4× moins de ticks CPU) + cache unique de rangées settled/live.
- Retrait des panneaux lourds (`⇧Tab` scrollback focus, viewer plein écran, `Ctrl+F`, `Ctrl+R`, `Ctrl+Q`, `/sessions` 3 colonnes, clic souris, repli manuel).

### Cache hit LLM & protocole
- Propagation complète de `cached_tokens` : `PullChunk.Usage`, `Event.UsageRecorded`, `State.tokens_cached` / `last_cached_tokens`, lecture de `prompt_tokens_details.cached_tokens`, `cache_read_input_tokens` et `input_tokens_details.cached_tokens`.
- Préfixe système figé par session (`State.cached_system_prompt`, invalidé uniquement sur `WorkspaceChanged`).
- Regroupement des `ToolRequested` consécutifs d'un même reply dans un seul message `assistant.tool_calls` (préfixe KV-cache stable inter-tours).
- Respect de `ModelSpec.tools_supported` et normalisation `chat_url` (suppression du double slash `//chat/completions`).
- Correctifs SSE Responses API (`response.completed` pose `seen_delta = true`, `output_item.added` conserve `item.arguments` initial, `item_id ?? call_id`).
- Fermeture propre du `BodyHandle` sur timeout (`pull_http_finish_stream`).
- Rétablissement du message dédié HTTP 429 en streaming ; alignement du commentaire `retry_delay_ms` (`1000 ms × 2^attempt`).

### Fiabilité & sécurité
- Correction de la boucle infinie de compaction (`last_prompt_tokens` remis à `0`).
- Protection contre les messages `role: "tool"` orphelins après compaction (`agent.blood`, `events.blood`).
- `UsesReply` ne réutilise plus de tool-calls générés contre le prompt de résumé.
- `context_chars` compte désormais `tool_calls[].function.arguments`.
- Exposition et prise en charge de `offset`/`limit` dans l'outil `read_file`.
- Alignement de `tool_effect("todo_write")` sur `.Write`.
- `json_escape` complet pour tous les caractères de contrôle `< 0x20`.
- `stdio_framed_rpc` ne confond plus `"id":` dans le contenu d'un fichier LSP avec une requête RPC.
- `summarize` exclut le message `system` du corps résumé et ferme le flux sur `.Cancelled`.
- **Sécurité** :
  - `scan_jobs` / `job_kill` n'acceptent que les lignes `résultat … ok=true:` émises par `ToolCompleted` (bloque l'injection de PID depuis un fichier lu ou un prompt).
  - `auth.toml` écrit de façon atomique (`.tmp` + `rename`) ; support de `http://[::1]`.
  - `is_sensitive_env_key` insensible à la casse, filtre aussi `*_TOKEN`, `*_SECRET`, `*_PASSWORD`, `SSH_AUTH_SOCK`.
  - `policy.is_sensitive` insensible à la casse sur tous les motifs (`.KEY`, `.PEM`, `ID_RSA`, `CREDENTIALS`, …).

### Performance & allègement du binaire
- `store.append_batch` : écriture d'un lot d'événements en **1 seule lecture** du journal (`O(N + K)` au lieu de `O(N × K)`).
- `prune_tool_results` réécrit en 1 passe d'indexation ; ne remplace plus un petit résultat (`≤ 160` octets) par un placeholder plus long.
- `delta_acc_apply_tool_frag` append en place dans `acc.calls[slot].args` (fin de la copie `O(N²)`).
- Suppression des dépendances externes **`pkg/toml`** (remplacée par `src/toml_mini.blood`) et **`pkg/fuzzy`** (remplacée par un scoreur pur dans `src/tui_input.blood`).
- Extraction des helpers hors de `run_turn` pour limiter la duplication monomorphisée.
- Ajout de `tools/build-slim.sh` (strip, retrait `.blood_blame`/`.comment`, option `--pack` auto-extractible `xz -9e`).
