# Changelog

Toutes les modifications notables de **a1code** sont documentées dans ce fichier.
Le format s'inspire de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/).

## [0.1.5] - 2026-12-30

### TUI & streaming live Code Mode
- [PR #20](https://github.com/agonn78/a1code-blood/pull/20) — espacement autour des règles `───` (remplacé côté TUI par PR #21) et streaming live des sous-outils `SubTool*` pendant la VM `execute` (`sub_tool_event_of`, `SubToolEventSink`, `bridge_call_live` / `BridgeJsHostLive`, boucle post-VM passée en `emit` sans doublon).
- [PR #21](https://github.com/agonn78/a1code-blood/pull/21) — accueil épuré (mini-scorpion corail 4 lignes, bordures `#555555`, footer sans pilules sur l'accueil), retrait des séparateurs `───` du transcript, cartes d'outils individuelles 2 lignes (verbes français, résumés exacts, cartes diff, aperçu déplié borné, zones cliquables, plafond 20 cartes, `tools/tui_smoke.py` mis à jour), et conservation du streaming live `SubTool*` Code Mode.

### Sécurité, policy, sandbox & secrets
- [PR #23](https://github.com/agonn78/a1code-blood/pull/23) — durcissement de `policy` (chemins sensibles, alias, options dangereuses `bash_readonly_proof`, dépliage des wrappers `bash`).
- [PR #25](https://github.com/agonn78/a1code-blood/pull/25) — nouveau module `secrets.blood` (masquage des secrets) et validation des bases d'API (garde URL loopback).
- [PR #26](https://github.com/agonn78/a1code-blood/pull/26) — durcissement `bwrap`, masquage des secrets du `$HOME`, métadonnées workspace en lecture seule et verrouillage `git` (`GIT_ALLOW_PROTOCOL=none`).

### Résilience HTTP, stockage & budget
- [PR #22](https://github.com/agonn78/a1code-blood/pull/22) — lecture tolérante du store, réparation de fin de ligne, registre `usage.jsonl` et option `--max-cost`.
- [PR #24](https://github.com/agonn78/a1code-blood/pull/24) — résilience HTTP (`Retry-After-ms`, extraction JSON d'erreurs, arrêt immédiat sur quota, repli unique HTTP 400 sans `reasoning`).
- [PR #34](https://github.com/agonn78/a1code-blood/pull/34) — `cache_control` éphémère (branché sur `supports_prompt_cache_key`), délais de connexion courts (`2 500/5 000/10 000 ms`) et `StreamGuard`.
- [PR #39](https://github.com/agonn78/a1code-blood/pull/39) — modules `question_form.blood` (formulaire multi-questions 1–4 questions, multi-select, notes, champ libre « Autre », revue) et `cost_guard.blood` (plafond budgétaire interactif), clés TOML rétrocompatibles `cost_limit_usd` et `next_steps`.

### Agent, mémoire, skills, compaction & `/side`
- [PR #27](https://github.com/agonn78/a1code-blood/pull/27) — mémoire persistante Markdown `memory.blood` plafonnée à 16 Ko et injection dans le prompt système.
- [PR #29](https://github.com/agonn78/a1code-blood/pull/29) — `activate_skill`, `.agents/skills`, `allowed-tools`, mentions `@"a b.txt"` et `@skill:<nom>`, `extract_tool_preamble`, `fair_share_budgets` et verdicts hooks durcis.
- [PR #35](https://github.com/agonn78/a1code-blood/pull/35) — modules `roles.blood` (rôles d'agents Markdown, `load_agent_roles`) et `file_locks.blood` (verrous de fichiers).
- [PR #37](https://github.com/agonn78/a1code-blood/pull/37) — module `next_steps.blood` (suggestion d'action suivante désactivable) et helper `volatile_context` séparé du préfixe système stable.
- [PR #41](https://github.com/agonn78/a1code-blood/pull/41) — module `side_qa.blood` (snapshot `/side` lecture seule borné) et état de compaction enrichi (seuil 85 %, garde anti-rafale).

### Outils, journal de changements, MCP/LSP & images
- [PR #30](https://github.com/agonn78/a1code-blood/pull/30) — `patch_file.blood` (patch unified diff transactionnel) et `ReadGuard` sur `glob`/`grep`.
- [PR #31](https://github.com/agonn78/a1code-blood/pull/31) — `changes.blood` (journal conflit-safe par hash, `undone.json`) et `sanitize_title` dans `store.blood`.
- [PR #32](https://github.com/agonn78/a1code-blood/pull/32) — dimensions PNG/GIF/JPEG, redimensionnement, aperçu ANSI et gestion des chemins d'images déposés.
- [PR #36](https://github.com/agonn78/a1code-blood/pull/36) — `mcp_lsp_helpers.blood` (helpers MCP directs `stdio_rpc` et diagnostics LSP multi-serveurs `lsp_begin`/`lsp_exchange`).

### CLI, revue, diagrammes, mise à jour & saisie
- [PR #28](https://github.com/agonn78/a1code-blood/pull/28) — mode `ask --stream-json` et sous-commande `a1code review` typée (`review_core.blood`).
- [PR #33](https://github.com/agonn78/a1code-blood/pull/33) — `update.blood` (vérification semver/SHA-256) et sous-commande `update --check`.
- [PR #38](https://github.com/agonn78/a1code-blood/pull/38) — `tui_input.blood` (repli des longs collages, stash de brouillon et recherche dans l'historique).
- [PR #40](https://github.com/agonn78/a1code-blood/pull/40) — `mermaid_render.blood` (rendu Mermaid ASCII), `diff_viewer.blood` (visionneuse de diff unifié / côte à côte) et sous-commandes CLI `diff-view` / `render-diagram`.

### Vérifications
- **Blood `0.0.26`** : `blood check` OK, `blood lint` exit 0 (**0 warning bloquant, 0 `unwired_export`**), **1 052/1 052 tests** verts (`BLOOD_THREADS=1 blood test`), `tools/proxy_smoke.py` OK, `tools/tui_smoke.py` OK, `build-slim.sh` (**1 358 879** octets packés, payload xz **1 358 528**, brut **4 802 784**), binaire `--version` = `a1code 0.1.5`.

## [0.1.4-update] - 2026-12-29

### Streaming live des événements d'outils & timeline entrelacée ([PR #18](https://github.com/agonn78/a1code-blood/pull/18))
- **Agent & pont runtime** (`src/agent.blood`, `src/runtime_bridge.blood`) : service `a1code.agent.EventSink` (`NullEventSink`, `RecordingEventSink`) + `emit_live(...)`, émission au fil de l'eau des lots séquentiels `task`, `NullEventSink` interne dans `run_subagent_turn` (aucune fuite d'outils enfants vers le parent), les wrappers `run_turn*` (`src/main.blood` inchangé) et `runtime_bridge.bridge_call`. `manual_compact` reste sur `emit` et `emit_tool_progress` reste limité à `depth > 0`.
- **TUI & smoke E2E** (`src/tui.blood`, `tools/tui_smoke.py`) : `Msg.TurnEvent { event }` + `TuiEventSink` (`sink.send` fiable/FIFO), état live isolé (`live_state`, `live_pending` borné à 64, `cache_turn_rows` séparé avec `live_compaction_base`), nettoyage symétrique (`reset_live_turn`) sur `launch_prompt`, `/compact`, changement de session, `TurnDone`, `TurnFailed`, `BangDone`, Échap / Ctrl-C, promotion sans doublon de `app.live` sur `AssistantDelta`/`AssistantText`, purge sur `ToolRequested`, `UserPrompt` ignoré (déjà dans `pending_echo`), `UsageRecorded` sans vider `app.live`, affichage des outils en cours (`ToolPending`, appariés par `call_id`, visibles même en mode compact), repli sous-agent live dans `find_subagent_summary`.
- **Correctifs de `.GroupHead`** : la troncature préserve `✓`/`✗` et ` · ctrl+o`, et ajout de `(+N)` au-delà de 4 catégories.
- **Vérifications (Blood `0.0.26`)** : **867/867 tests** (`BLOOD_THREADS=1`), `blood check` OK, `blood lint` exit 0 (0 warning bloquant, 0 `unwired_export`), `build-slim.sh` (**1 111 935** octets compressé / **3 442 608** brut), `proxy_smoke.py`, `tui_smoke.py` (dont `événements live`) et smoke `ask` OK, CI PR #18 verte.

## [0.1.4-hotfix] - 2026-12-29

### Migration Blood 0.0.26 ([PR #15](https://github.com/agonn78/a1code-blood/pull/15))
- Toolchain épinglée sur **Blood 0.0.26** (`package.blood`, `package.lock`, `.github/workflows/ci.yml` et `release.yml`), avec `terminal` et `ui.tokens` en dépendances directes.
- Rewrite `tui.Color` → `ui.tokens.PackedColor` et `terminal.ColorDepth` → `std.sys.ColorDepth` ; adaptation à la viewness des boucles `for` ; suppression des BOM UTF-8 dans `runtime_compiler.blood` et `runtime_compiler_tests.blood`.

### Correctifs SSE, Thoughts, observateur sous-agents, timers & conclusion finale ([PR #16](https://github.com/agonn78/a1code-blood/pull/16))
- **Transport & parsing SSE (F1–F10)** : file FIFO ordonnée `PullQueued`, rejet des flux vides ou *reasoning-only*, prise en compte de `finish_reason` et validation `[DONE]`/EOF, `"error": null` ignoré, `cap_tail_utf8` conservant le suffixe, idle timeout de 60 s avec fermeture propre et message distinct, `reasoning_details` `summary`/objet et garde des champs vides, framing SSE multi-lignes/BOM/CRLF/CR borné à 1 Mio, annulation mono-thread, `chat_reply_streaming` unifié, en-tête `Accept: text/event-stream`, `usage.total_tokens` seul, durcissement anti-faux-positif de `extract_text_tool_calls`.
- **Boucle agent & journalisation** : `emit_tool_progress` limité à `subagent_depth > 0`, dédoublonnage `bash bash -lc`, `DeltaSink.thinking_end()`, conclusion finale sans outils garantie sur `budget`/`boucle`, préservation du préambule natif et du texte partiel sur erreur transport non annulée, parité `events.compacted_history` avec le chemin `.a1code/segments` sous `workspace`, statut `ok`/`status` de `run_subagent_inline`.
- **TUI** : `apply_subagent_progress` défensif et reset sur reprise, `thinking_accumulated_ns` + `Msg.ThinkingEnd` sans effacer `live_thinking`/`thought_label`, pause Échap, nettoyage `TurnFailed`, reset `turn_started_ns`, notices `"arrêt :"` persistantes, livraison fiable `sink.send` avec inbox 256, cache transcript immuable `base_len` + `set_session` + `cache_rows_gen` + `live_gen`, finitions du prompt `> `, `truncate_display` et `trunc_ellipsis`.

### CI & Vérifications
- **855/855 tests** verts sous Blood `0.0.26` (`BLOOD_THREADS=1`), `blood check` OK, `blood lint` exit 0 (0 warning bloquant), `build-slim.sh` (**1 108 679** octets packés / **3 437 552** brut), `proxy_smoke.py`, `tui_smoke.py` et smoke `ask` OK ; CI PR #15 et PR #16 vertes.

## [0.1.4] - 2026-12-29

### A1 Runtime & Code Mode opt-in ([PR #14](https://github.com/agonn78/a1code-blood/pull/14))
- Intégration complète d'**A1 Runtime** (Lots 0–8) en pur Blood (`runtime_lexer`, `runtime_parser`, `runtime_ast`, `runtime_bytecode`, `runtime_compiler`, `runtime_value`, `runtime_builtins`, `runtime_vm`, `runtime_bridge`) et suites `runtime_*_tests.blood` (dont 25 tests E2E/DoS, compatibles `BLOOD_THREADS=1`).
- **Code Mode opt-in** (`code_mode` dans `config.toml` et `ask --code-mode`) : n'expose que `search` et `execute` (`chat_tools_json_for` exclut `web_tools` quand `code_mode = true`), pont `JsHost` sécurisé (allowlist, budgets, `spill_note`, borne JSON `search_runtime_tools_limit(..., lim_s.max_output_bytes)`), et événements `SubToolRequested`, `SubToolApprovalDecided`, `SubToolCompleted` (projetés dans le transcript, exclus de `history`, câblés dans `checkpoints_after_seq`/`edit_headers`/`modified_files`).
- Gain mesuré en contexte avec `code_mode` (incluant `## Format des réponses`) : **16 095 → 6 990 octets** (**−9 105 octets / ~−2 276 tokens**, **−56,6 %**).
- Durcissement OSC BEL/ST et `ESC \` hors OSC dans `sanitize_arg_text` (`src/tui_style.blood`).
- Fusion propre avec l'ensemble des correctifs `v0.1.3-patch2` (PR #6–#11) et `v0.1.3-patch3`.

### Notification compacte & contexte indépendant des sous-agents ([PR #12](https://github.com/agonn78/a1code-blood/pull/12))
- Remplace le pavé de résumé automatique dans le transcript par **1 seule ligne compacte cliquable** : `✓ <nom> · terminé en 12.4s` / `✗ <nom> · échec après 8.2s` (`duration_ms: u64 = 0u64` mesuré via `std.sys.Clock.now()`, rétrocompatible avec les anciens `session.jsonl`). Le résumé complet reste conservé dans `subagents[i].summary` et le journal, accessible à la demande (clic ou `/subagents open <id>`).
- Rétrocompatibilité d'affichage des anciennes lignes `sous-agent <id> ok|error: …` repliées en 1 ligne compacte cliquable.
- **Contexte indépendant** : `parent_context = ""` (suppression de la copie des 10 derniers messages parent et du préfixe `[contexte du tour parent]`). Seule la mission (`req.prompt`) est transmise au modèle enfant, et le retour revient uniquement vers le parent (`ToolCompleted` / `tool_result`).

### Auto-expiration des notices temporaires & séparateur utilisateur ([PR #13](https://github.com/agonn78/a1code-blood/pull/13))
- Les notices temporaires de la barre de statut disparaissent automatiquement après **2,5 s** (`NOTICE_TTL_NS = 2_500_000_000u64`, `sync_notice_ttl` exécuté dans `draw_app` grâce à `tick_ms: 500` de `pkg/tui` 0.0.22). Les erreurs, avertissements (`attention`/`avertissement`), opérations en cours (`…`) et `en file (…)` restent persistants.
- Séparateur horizontal discret `─` pleine largeur (`pal.faint`) ajouté avant chaque nouveau message utilisateur (`user:` réglé et `pending_echo` live), sans jamais doubler deux règles consécutives et sans séparateur avant le tout premier message sous le hero.

### CI & Tests
- `.github/workflows/ci.yml` exécute désormais `BLOOD_THREADS=1 blood test` pour éviter l'OOM sur runner `ubuntu-24.04` (16 Go RAM) : ex. `agent.blood` **15,1 Go → 0,8 Go**, `runtime_e2e_tests.blood` **11,7 Go → 0,6 Go / 13,5 s → 2,7 s**.
- Vérifications locales : `merge/a1-runtime-014` (`d8ebe16`) = **40/40 fichiers / 814 tests uniques** verts sous `BLOOD_THREADS=1`, `build-slim.sh` (**1 381 579 octets** packés, brut **4 499 392**), `tui_smoke.py` et `proxy_smoke.py` OK ; `release/0.1.4` (`50b29c0`, PR #12 + #13 + #14) = `package.lock` inchangé, `blood check` OK, `blood lint` (**0 warning, 0 `unwired_export`**), **331/331 tests** verts sur `events.blood`, `agent.blood`, `tui.blood`, `runtime_e2e_tests.blood`.

## [0.1.3-patch3] - 2026-12-29

### Prompt de compaction structuré en 8 sections (`d56bc0d`)
- `summarize_with` annonce que le résumé remplacera l'historique et demande une réponse dans la langue de l'utilisateur, uniquement avec ces 8 sections : `1. Objectif courant`, `2. Consignes et interdictions de l'utilisateur (citées mot pour mot)`, `3. Fichiers lus/modifiés et faits vérifiés (chemins, nature des changements)`, `4. Fait / reste à faire`, `5. Décisions et leurs raisons`, `6. Erreurs et essais échoués (message exact, à ne pas répéter)`, `7. Environnement et outils : chemins absolus, commandes exactes (build, tests), versions, variables nécessaires, pièges connus, recopiés à l'identique`, `8. Prochaine étape immédiate`.
- Règles anti-dérive et anti-hallucination : si un résumé précédent existe, le mettre à jour sans perdre ses consignes ni les informations d'environnement encore valables ; `N'invente rien ; signale ce qui n'est pas vérifié.` ; `Écris « aucun » si une section est vide.` ; `Ne recopie ni le contenu des fichiers ni les longues sorties.` ; ne jamais écrire de clé, jeton ou mot de passe (indiquer seulement où les trouver) ; `Aucun appel d'outil.`.

### Correction du bug de troncature (`4. F`) & suppression de la limite de tokens
- Le résumé de compaction n'est plus tronqué à 2 000 caractères : retrait de `truncate_chars(text, 2000)` dans `summarize_with` ; un résumé long (test de 4 500 caractères) est conservé intégralement, sans coupure en `4. F`.
- Retrait de l'objectif `1 500 tokens` du prompt de compaction, remplacé par un objectif de concision sans troncature ni limite de tokens (`sans limite de tokens`) : les consignes, faits vérifiés, l'environnement et les erreurs passent avant la concision.
- Capture `tokens_in`/`tokens_out` depuis `PullChunk.Usage` du résumé et propagation sur `Event.ContextCompacted` (transcript `compacté jusqu'à N (in=…, out=…): …`, sinon format historique inchangé), rétrocompatible avec les anciens `session.jsonl` (champs absents décodés à 0, ancien format toujours lu par la TUI).

### Bloc de compaction repliable & dividers HR
- Section séparée `▸ Compacté (xxx tokens IN / xx tokens out)` repliée par défaut (sans usage : `▸ Compacté (cliquer pour afficher)`), dépliable/repliable au clic ; le résumé Markdown complet (8 sections) s'affiche dans son propre bloc continu à rail `│ ` et fond subtil `#141418`, avec entête/pied cliquables et repli au clic.
- Séparateurs horizontaux discrets (`─`) pleine largeur pour aérer la compaction et les groupes d'actions (`edit`, `write_file`, lectures, `bash`, `task`), sans empiler deux règles consécutives ; les règles de fin d'un groupe d'outils et le démarrage de la compaction sont dédoublonnés.

### Sous-agents à tours illimités
- `subagent_max_turns = 0` par défaut et conservé tel quel (plus de clamp `1..=50`) ; `explore` n'est plus plafonné à 10 tours : `max_turns = 0` s'applique à tous les sous-agents et la boucle tourne tant que `max_turns == 0 || turn < max_turns`, façon Claude Code / OpenCode.
- Protection conservée par l'anti-boucle (3 échecs identiques), `CancelToken`/Échap et l'auto-compaction (pas de nouvel appel modèle après annulation) ; `run_subagent_inline` ne force plus `1` tour quand `max_turns == 0`.

### Sous-agents multi-lignes cliquables
- Bandeau live sous le spinner : 1 ligne par sous-agent (agent, modèle, activité, durée, `/subagents`), plafond relevé à 8 lignes (`MAX_STRIP_ROWS`, adapté à la hauteur du terminal) puis ligne `(+N autres sous-agents · cliquer)` cliquable ouvrant le menu `/subagents` ; affiché aussi pour les sous-agents d'arrière-plan même hors tour (`!app.busy`), tant que `!app.pending`.
- Lignes et branches `task` du transcript cliquables (clic ouvre la vue session lecture seule du sous-agent), comme les lignes du bandeau ; dans la vue session, boutons `[← Retour]` et `[Annuler]` (si en cours) cliquables en plus des raccourcis clavier, défilement molette conservé.

### TUI mouse-friendly partout
- Clic gauche SGR (coordonnées 0-based) priorisé aide → approbation → question → menu → pièces jointes → zones cliquables du transcript/footer, les raccourcis clavier restant tous disponibles : entête/pied du bloc de compaction (repli/dépli), entête de groupes d'outils (`Ctrl+O` conservé), lignes/branches et bandeau des sous-agents, `[← Retour]`/`[Annuler]` de la vue sous-agent.
- Choix d'approbation (`1/2/3`, dont `2` = Toujours session `*`) cliquables ; options de `ask_user_question` cliquables ; items de menus (`/models`, `/effort`, `/sessions`, `/subagents`, palette slash) cliquables avec fermeture d'un clic hors menu ; aide `/help` fermée par un clic n'importe où ; pilules du footer (`modèle` `/models`, `effort` `/effort`, `subagents` `/subagents`, `thinking` `/thinking`, `web` `/web`, `file` `/queue`, `?` `/help`) cliquables dans l'espace libre sans toucher à l'invariant `cache` + `crédits` ; pièces jointes existantes (`✕` retire, corps sélectionne) conservées.

### Tests & CI
- Suite complète : **555 tests** ; `blood check` et `blood lint` (0 warning, 0 `unwired_export`) verts ; `tools/tui_smoke.py` (dont `clickable_footer_scenario`) et `tools/proxy_smoke.py` OK.
- Compression : `xz --x86 --lzma2=preset=9e,dict=4MiB,pb=0,lc=4,mf=bt3,nice=112`. Mesure informative de la release : **1 108 771 octets** packés (payload xz 1 108 420, brut **3 496 800**).

## [0.1.3-patch2] - 2026-12-29

### Approbation « Toujours » = wildcard de session `*` ([PR #6](https://github.com/agonn78/a1code-blood/pull/6))
- Le choix `2`/`a` (« Toujours ») pousse le wildcard de session `"*"` dans `TuiApprovals` : toute demande d'approbation passe ensuite sans re-prompter (`bash`, `shell=true`, interpréteurs, `curl`, `read_file`, `edit`, `write_file`, `grep`, `glob`, sous-agents…), **hors** `Deny` sensibles (`.env`, `.ssh`, `.key`, `.pem`…) qui restent bloqués en amont par la policy.
- Notice « autorisation de session activée (hors écritures sensibles) », invite `2  Toujours (session : tout autoriser hors sensibles)` ; libellés/portées historiques (`grant_key`/`grant_scope_label`) conservés et testés.

### Suivi live et vue session des sous-agents ([PR #7](https://github.com/agonn78/a1code-blood/pull/7))
- Suivi live des sous-agents (démarrage, appels d'outils, deltas, statut), menu interactif `/subagents` sans argument, vue session **lecture seule** des sous-agents (`/subagents open <id>`) et annulation (`/subagents cancel <id>`), y compris pendant un tour.

### HTTP 429 OpenRouter : `X-Should-Retry` et `X-RateLimit-*` ([PR #8](https://github.com/agonn78/a1code-blood/pull/8))
- `X-Should-Retry: false` arrête immédiatement les retentatives ; `X-RateLimit-*` (`X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`) est lu et résumé dans l'erreur (jamais la clé API). `Retry-After` reste honoré jusqu'à 60 s, `X-RateLimit-Reset` au-delà de 60 s arrête avec un détail explicite ; backoff sinon. Tests avec horloge simulée (`std.sys.Clock.Test`).

### Cohérence texte et streaming ([PR #9](https://github.com/agonn78/a1code-blood/pull/9))
- Séparateur streaming `"\n\n"` entre texte pré-outil et texte de l'itération suivante (le séparateur n'est émis que si nécessaire), `USAGE` complet et cohérent (typographie, toutes les commandes de session, `/thinking` inclus), messages FR/EN, formatage des réponses centralisé dans `prompt.blood`.

### Thinking en temps réel gris discret ([PR #10](https://github.com/agonn78/a1code-blood/pull/10))
- `/thinking [on|off]` (opt-in `show_thinking = true` dans `config.toml`) affiche le raisonnement en direct en gris discret pendant le tour, avec l'indicateur `Thought for X.Y sec` en fin de raisonnement (une décimale, assaini ANSI, borné à 16 Kio, jamais journalisé) ; utilisable pendant un tour sans mise en file. `PullChunk.ThinkingText` / `DeltaSink.thinking_delta` transportent le texte en mémoire volatile uniquement.

### Syntax highlighting éditorial ([PR #11](https://github.com/agonn78/a1code-blood/pull/11))
- Rendu markdown éditorial, lexeur **stateful** (commentaires/blocs multi-lignes), `CodeLang.Diff` pour les fences diff, largeurs de cellules terminal (CJK/emoji) et palette canonique WCAG (`quiet` `#8A8A8A`, `faint` `#7D7D7D`), aides et palette alignées.

### Tests & CI
- Suite complète : **546 tests** ; `blood check` et `blood lint` (0 warning, 0 `unwired_export`) verts ; `tools/tui_smoke.py` et `tools/proxy_smoke.py` OK.
- Compression : `xz --x86 --lzma2=preset=9e,dict=4MiB,pb=0,lc=4,mf=bt3,nice=112`. Mesure informative de la release : **1 093 155 octets** packés (payload xz 1 092 804, brut **3 443 808**).

## [0.1.3-patch1] - 2026-12-29

### Saut de ligne Shift+Enter ([PR #4](https://github.com/agonn78/a1code-blood/pull/4))
- `is_newline_shortcut` insère un saut de ligne sur `Shift+Enter`, `Alt+Enter`, `Ctrl+J` et LF (`code == 10`) avant la soumission `KEY_ENTER`, y compris pendant `app.busy` (sans mise en file). `raw_is_bare_lf`/`normalize_key_event` rétablissent un LF brut normalisé par `terminal.decode` ; le menu slash auto se ferme proprement au lieu d'exécuter la commande. `help_text()` mis à jour, tests unitaires + `newline_scenario` (`tools/tui_smoke.py`).

### Suppression interactive des images collées ([PR #5](https://github.com/agonn78/a1code-blood/pull/5))
- Géométrie pure `chip_rects`/`chip_hit_at` (`src/image_input.blood`, format `[Image N · TYPE · TAILLE]` préservé) : corps de chip sélectionnable, zone `×` cliquable uniquement si entièrement visible.
- Navigation clavier dans le composer : `↓` en dernière ligne hors historique sélectionne une pièce, `←`/`→` changent de chip, `Suppr`/`Backspace`/`x` la retirent, `↑`/`Échap` reviennent à la saisie sans annuler le tour ; toute autre touche rend la main au composer.
- Clic souris gauche SGR sur `×` (coordonnées 0-based, `attach_row` calé sur `ui_padding` en accueil et en conversation) pour retirer une pièce, clic sur le corps pour la sélectionner ; `draw_composer_and_footer` dessine les chips avec le `×` et un indice contextuel.
- `/image rm <n>` (alias de `/image remove <n>`), `/image clear` et `/image remove all` (alias `rm all`) retirent tout le brouillon en recalant la sélection ; aide, palette et tests unitaires mis à jour, plus `remove_image_keyboard_mouse_scenario` (`tools/tui_smoke.py`).

### Tests & CI
- Suite complète : **513 tests** ; `blood check` et `blood lint` (0 warning bloquant) verts ; `tools/tui_smoke.py` OK (`newline_scenario` et `remove_image_keyboard_mouse_scenario` inclus).
- Compression : `xz --x86 --lzma2=preset=9e,dict=4MiB,pb=0,lc=4,mf=bt3,nice=112`. Mesure informative de la release : **1 058 983 octets** packés (payload xz 1 058 632, brut **3 327 904**).

## [0.1.3] - 2026-12-29

### Images & presse-papiers (TUI)
- `/image <chemin>` joint une image locale (chemin relatif au workspace ou absolu, guillemets acceptés pour les espaces) ; `/image remove <n>` retire une pièce ; `/paste-image` et **`Alt+V`** collent l'image du presse-papiers. Les raccourcis sont dans l'aide, la palette et le menu.
- Badge sous le brouillon (`[Image 1 · PNG · 420 Kio]`), retrait possible, et pièces conservées avec leur message en file d'attente pendant un tour.
- Capture du presse-papiers hors boucle UI via un **worker dédié** (canal borné séparé des crédits), avec délai maximal de 4 s et sortie bornée : sous WSL2, `powershell.exe -STA` convertit la capture Windows en PNG et vérifie sa taille (≤ 4 Mio) avant l'encodage Base64 ; sur Linux natif, `wl-paste` (Wayland) ou `xclip` (X11). Un `GET /credits` lent ne retarde plus un collage. Un presse-papiers sans image ou une erreur laisse le brouillon intact. Une capture annulée/remplacée ou la sortie interrompt le sous-processus en cours (≤ 25 ms) ; le worker ignore les requêtes obsolètes et, canal fermé, ne draine plus les entrées en attente. La sortie `stdout` est plafonnée avant accumulation (`MAX_BASE64_CHARS` + marge) et, après EOF, l'attente du processus se fait sans boucle active.
- Collage sûr pendant la saisie : une capture porte un identifiant (résultat obsolète ignoré après Échap ou abandon), Entrée est retenue tant que la capture du brouillon courant est en cours (aucun texte ne part sans l'image), et le résultat est remis par un envoi fiable (inbox et canal fermés avant de joindre les workers à la sortie). Le collage choisi dans la palette (`Ctrl+P` → `/paste-image`) ne remplace plus le brouillon.
- Après EOF de `stdout`, la boucle de capture n'appelle plus `read_stdout_within` à chaque cycle : elle attend directement la sortie du processus (`wait_within` par tranches de 25 ms), sans syscall de lecture inutile.
- File d'attente : le drainage envoie directement le message et ses images sans écraser le brouillon courant, ne dépend plus d'une capture en cours, exécute les commandes locales (`/…`, `!cmd`, `exit`/`quit`) sans réinjecter leur texte dans le composer (curseur, undo et images du brouillon préservés) et retire le premier élément en place (`Vec.remove(0)`) seulement après acceptation. Une file bloquée par la capacité image n'est jamais dépassée par un nouveau message ; elle repart après un changement de modèle ou un `/models refresh` qui la débloque. Chaque entrée est rattachée à l'époque de sa session : une reprise, `/new`, `undo`/`rewind` ou `/cd` vide la file de l'ancien contexte avec une notice, et aucune entrée obsolète ne peut être drainée dans une autre session. `/queue` affiche l'état de la file et `/queue pop` restaure la tête (texte et images) dans le composer sans écraser un brouillon non vide ni perdre les éléments suivants (hors tour actif, la suite repart automatiquement). La saisie de clé met le drainage en pause : aucun prompt, second `/connect` ou `/queue pop` n'est exécuté pendant le mode clé, et la file reprend à la sortie du mode clé (Entrée ou Échap).
- Saisie de clé (`/connect` sans argument) : le brouillon est mis de côté pendant la saisie masquée puis restauré après Entrée ou Échap ; une commande différée ne peut plus enregistrer ni effacer le brouillon courant.
- Formats acceptés par signature binaire : PNG, JPEG, WebP, GIF. Plafonds : **4 images**, **4 Mio par image**, **8 Mio au total**. Lecture fichier bornée (`read_regular_bounded`).
- Capacité image lue dans `architecture.input_modalities` du catalogue (`ModelInfo.supports_image` + marqueur `image_capability_known`) et **liée à la base API normalisée** (`ModelInfo.catalog_base`) : un modèle texte, une fiche d'une autre base ou une capacité inconnue refuse l'envoi **sans POST** en conservant brouillon et pièces. Un ancien cache sans provenance reste lisible mais sa capacité image est inconnue. `/base` invalide la fiche active ; `/models refresh` la met à jour depuis la réponse reçue même si l'écriture du cache échoue, et un catalogue reçu vide fait autorité sur une ancienne fiche disque.
- Envoi Chat Completions conservé : le message `user` avec images utilise un tableau `content` (`text` d'abord, puis `image_url` par image avec `data:<mime>;base64,…`) ; les messages texte gardent leur forme historique. Un corps JSON trop long pour une ligne de configuration curl (deux images de 4 Mio, soit plus de 10 Mio de Base64) est découpé en directives `json` sur stdin, sur des frontières UTF-8 et sans fragment commençant par `@` : curl reconstitue un seul POST intact.
- Les images restent attachées au message utilisateur pendant tout le tour (appels d'outils et compaction les réinjecte si besoin) puis sont retirées de l'historique inter-tours sans recopie lorsqu'un tour n'a pas d'image. Les libellés sont calculés sans cloner le Base64. Le journal ne conserve que le libellé (`UserPrompt.image_note`), jamais le Base64 ; un tour suivant sans nouveau collage n'envoie pas l'ancienne image.

### Web Search & Web Fetch (TUI, OpenRouter)
- `/web [on|off]` active (opt-in, désactivé par défaut) les server tools OpenRouter exécutés côté serveur dans Chat Completions : `openrouter:web_search` (`engine: "exa"`, `max_results: 5`, `max_total_results: 15`, `max_uses: 5`) et `openrouter:web_fetch` (`engine: "exa"`, `max_uses: 5`, `max_content_tokens: 20000`). Aucune boucle d'outils côté client : OpenRouter exécute les recherches/fetches et renvoie le contexte au modèle.
- Les deux outils ne sont ajoutés au tableau `tools` que sur la base OpenRouter globale (`https://openrouter.ai/api/v1`) ; les bases régionales (`eu.`/`us.`), locales ou personnalisées sont refusées par `/web on`, et `/base` désactive les outils web. Outils Beta facturés par OpenRouter en plus des tokens (Exa : ~$0,007/recherche `auto`, ~$0,001/fetch).
- Le corps `tools` est construit par `chat_tools_json_for(cfg)` (les outils `function` du harness restent inchangés) ; `/web` est dans l'aide, la palette et le menu. `HttpModel` le reconstruit dans `reply`, `reply_streaming` et `open` : Blood 0.0.22 refuse un `let` de layer dont l'initialisation appelle une fonction (`layer_step`), contrainte documentée dans le code. La notice d'activation et `/help` rappellent que les server tools sont Beta, facturés par OpenRouter en plus des tokens et non persistés entre lancements ; la comparaison de base de `web_tools_supported` reste exacte et sensible à la casse (`HTTPS://OPENROUTER.AI/api/v1` non activé).

### Approbations « toujours » et padding TUI
- Grants de session « toujours » élargis avec bon sens : `bash` sans shell couvre un préfixe stable `cwd + programme [+ sous-commande]` (`git status*`, `blood test*`, `ls*`), donc une seconde commande de même portée ne redemande plus ; `git push` ou un autre `cwd` redemande, le `cwd` étant normalisé (`.`, `./`, `src/` → `""`, `""`, `src`) et affiché dans le libellé quand il est non vide (`bash git status* (src)`). `grep`/`glob` sont couverts par outil + dossier (le `needle`/`pattern` ne redéclenche plus) uniquement avec un JSON décodable. Restent épinglés à l'`args_json` exact : `shell=true`/`background`, binaires qualifiés par un chemin (`/bin/sh`, `/bin/rm`, `/usr/bin/git`), `pip`/`pip3`, les familles versionnées `python`/`python-3`/`pypy`/`node`/`perl`/`ruby`/`php`/`lua`/`bun`/`deno`/`pwsh`, les alias `nodejs`/`luajit`/`pythonw`, interpréteurs et enveloppes (`sh`, `bash`, `env`, `sudo`, `timeout`, `nohup`, `awk`, `sed`, `find`…), outils destructifs, distants ou d'archivage (`rm`, `dd`, `chmod`, `mv`, `cp`, `tar`, `curl`, `ssh`, `nc`, `gzip`, `gunzip`, `xz`, `zip`, `7z`, `patch`, `openssl`, `ftp`, `sftp`, `crontab`, `systemctl`…), JSON illisible, `cwd`/binaire/sous-commande/`path` contenant un caractère de contrôle C0/DEL, C1 UTF-8 ou BiDi (anti-collision et anti-falsification du libellé), et tout chemin sensible (`edit`/`write_file`/`read_file` gardent leur clé par chemin exact). Un champ `path` parasite dans les arguments `bash` est ignoré pour le grant. L'invite d'approbation affiche la portée réelle (`2  Toujours (session : bash git status*)`) et tronque ses libellés en cellules terminal.
- Padding global de la TUI : 2 colonnes et 1 ligne de marge (`ui_padding`, replié à zéro sous 24×10 cellules), appliqué aux conteneurs racine de l'accueil, de la conversation et de l'aide ; le rendu travaille dans les dimensions intérieures et les règles/fonds s'arrêtent à la marge droite. Les retraits manuels ad hoc (footer, menu, approbation, pièces jointes, question) sont retirés pour un alignement cohérent, notamment sous tmux/kitty. `draw_approval` assainit entièrement sa sortie via `terminal.push_sanitized`/`text_untrusted` (nom d'outil tronqué, résumé, diff et options) et tronque ses libellés en largeur d'affichage (`display_width`/`truncate_display`) ; la barre de statut réserve toujours au moins un espace entre gauche et droite, avec un repli `gap` sûr quand la place manque. `app.pending_tool`/`app.pending_args` sont nettoyés avec `app.pending_path` à chaque réponse, fin de tour ou clôture d'approbation. `tools/tui_smoke.py` fixe `PWD` au dossier de travail (smokes locaux indépendants du chemin d'invocation) et vérifie tout `effort_scenario` via `screen_text()` pour ne pas dépendre du rendu différentiel.

### Correctifs TUI et notifications
- `/connect <clé>` consomme le composer (un seul `consume_composer`, dans la branche `.Some`) ; le mode clé sans argument met le brouillon de côté puis le restaure, et une commande différée ne touche pas au brouillon.
- `/queue pop` hors tour : l'élément suivant de la file démarre immédiatement ; si son lancement est bloqué (image sous modèle texte), la notice d'erreur reste visible et aucun POST n'est émis. La file reprend à la sortie du mode clé, y compris après « erreur : clé API requise » (option A, documentée dans `AGENTS.md`) ; une notice d'erreur ou d'avertissement posée par `/connect` est conservée après la reprise si le lancement suivant n'en pose pas d'autre. `/help` rappelle que les outils web ne sont pas persistés entre lancements. `/connect` suivi d'espaces est traité comme sans argument.

### Cartes de diff et coloration syntaxique (PR #1)
- Cartes de modification stylisées pleine largeur pour `New`/`Write`/`Edit`, avec gouttière dynamique ; version courte de 8 lignes en mode compact et 60 lignes via `Ctrl+O`.
- Palette classique contrastée avec fond de diff uni séparé des spans syntaxiques ; lexeur multi-langages factorisé (`LangSpec` + `kw_in`, 17 profils `CodeLang`), coloration par langage dans les blocs markdown et mini-carte de diff dans `draw_approval`.

### Sous-agents multi-modèles (PR #2)
- Sous-agents multi-modèles : service `SubagentRunner` et implémentation `HttpSubagentRunner`, outils `task`, `list_models` et `subagent_cancel` (modèle et effort optionnels, reprise de session, arrière-plan et worktree git isolé, pas d'imbrication).
- Événements et journaux persistants de sous-agents (`.a1code/subagents/<id>.jsonl`), validation OpenRouter et suivi du coût ; approbations corrélées par sous-agent (`approval_broker_loop`) et commande `/subagents [cancel <id>]`.

### Approbations « toujours » par portée et padding global (PR #3)
- Grants « toujours » par portée : `cwd` normalisé, durcissement des caractères de contrôle C0/DEL, C1 UTF-8 et BiDi ; `bash` sans shell par préfixe stable, `grep`/`glob` par dossier, cas risqués épinglés à l'`args_json` exact.
- Assainissement `sanitize_display` ligne par ligne dans `draw_approval`/`approval_card_rows`, remise à zéro complète des champs `pending_*`, padding global `(2, 1)` (`ui_padding`, replié sous 24×10 cellules).

### Tests & CI
- Suite complète : **507 tests** (dont provenance base/modèle du catalogue, catalogue reçu vide autoritaire, commandes locales sans prise d'images, file rattachée à la session et rejet des entrées obsolètes, `/queue pop` avec restauration des images, file en pause pendant la saisie de clé, `/web` et sérialisation `openrouter:web_search`/`web_fetch` Exa sur base globale uniquement, invalidation `/base` et fiche mise à jour depuis la réponse en mémoire, nouveau : `/connect` composer/brouillon, `/queue pop` hors tour avec suite normale ou bloquée, sortie du mode clé après échec, `HttpModel.reply_streaming` et `open` avec server tools web, casse de `web_tools_supported`, `grant_key`/`grant_scope_label` par préfixe/cas risqués (chemins qualifiés, variantes versionnées, caractères de contrôle, JSON grep/glob illisible, cwd `.`), réutilisation réelle d'un grant `2u8` par `TuiApprovals`, padding global `(2, 1)`, bornes 24×10/23×10/24×9, rendu accueil/conversation/aide, libellés CJK à width intérieure et espace garanti dans la barre de statut). Les essais de 429 persistants utilisent l'horloge simulée `std.sys.Clock.Test` et vérifient les backoffs 1/2/4 s sans dormir. `blood check` et `blood lint` (0 warning bloquant) verts ; `tools/tui_smoke.py` OK (sous-agents et `/subagents` inclus).
- `tools/tui_smoke.py` est piloté par événements (réponses du serveur, marqueur du faux presse-papiers, journal, écran) avec échéances seulement en garde-fou, sans durée fixe de scénario et nettoie son répertoire temporaire (`TemporaryDirectory`). Il couvre `/image` avec espace dans le chemin, deux PNG de 4 Mio dans un seul POST exact (corps > 10 Mio, Base64 absent du journal), collage `Alt+V`/`/paste-image`, collage asynchrone pendant une réponse avec Entrée bloquée puis mise en file, conservation du brouillon pendant le drainage, refus sans POST sur modèle texte, drainage d'un message déjà en file quand le tour se termine pendant une capture, commandes locales `/title` et `!echo` qui ne prennent pas les images, collage via `Ctrl+P` qui préserve le texte, presse-papiers indépendant d'un `GET /credits` bloqué avec `BLOOD_THREADS=1`, blocage de file par capacité image puis reprise après `/model` sans dépassement, reprise d'une autre session en modèle vision sans envoi du message image bloqué dans la nouvelle session, `/queue pop` qui restaure texte et image sans perdre la suite, `/connect` différé qui préserve le brouillon et enregistre la clé tapée, file `[/connect , prompt]` mise en pause pendant la saisie de clé puis reprise après Échap, `/web` refusé sur base non globale sans envoyer de server tools, sortie presse-papiers de 6 Mo rejetée sans POST, captures annulées/remplacées et sortie pendant une capture sans requêtes fantômes ni attente, et deux bases exposant le même identifiant avec des capacités image différentes, plus : grille d'écran minimale (`Screen`) pour vérifier le texte réellement rendu malgré le rendu différentiel (compteur `en file (2)`), premier `Ctrl+C` armé puis confirmé avant la sortie pendant une capture (`appuyez encore sur ctrl+c pour quitter`) avec vérification que le faux `powershell.exe` est terminé, scénario `/connect` vide sans clé qui reprend la file (et vérifie la notice « clé API requise » avant la reprise), cas `/connect` avec espaces ; `Screen` ignore DEL et purge les octets UTF-8 en attente sur caractère de contrôle. L'annotation `::error` de la CI extrait la dernière ligne utile (ou la fin du log), tronque sur une frontière UTF-8 valide et neutralise `%`/CR/LF. Mesure locale : smoke TUI **13,2 s** environ (contre ~27 s d'attentes fixes nominales avant refactor).
- Un seul build Blood par CI et par release : `tools/build-slim.sh` accepte `--raw-out` et produit le brut et le packé depuis le même ELF ; les smokes utilisent le brut, la mesure de taille est informative et `--version` le packé.
- Compression : `xz --x86 --lzma2=preset=9e,dict=4MiB,pb=0,lc=4,mf=bt3,nice=112`. Mesure de la release : **1 056 143 octets** packés (payload xz 1 055 792, brut **3 319 840**).

## [0.1.2-effort] - 2026-12-28

Version dédiée au raisonnement OpenRouter : `/effort` s'adapte aux capacités du modèle et transmet `reasoning.effort`.

### TUI & OpenRouter
- `/effort` sans argument ouvre un menu des efforts de raisonnement supportés par le modèle courant (`reasoning.supported_efforts` du catalogue `/models`, dans l'ordre exposé ; `null` = tous les niveaux passerelle ; `none` masqué si `mandatory`), avec une entrée `défaut` pour le réglage OpenRouter. `/effort <niveau>` valide le niveau contre le modèle ; un ancien cache invite à `/models refresh`, et le choix revient au défaut au changement de modèle.
- Les requêtes Chat Completions envoient `reasoning: {effort: ...}` quand un effort explicite est choisi, et omettent le champ pour le défaut. Les métadonnées `reasoning` sont mises en cache dans `models_cache.json` (ancien cache toujours lisible).
- `/models refresh` recharge la fiche `reasoning` du modèle courant et réinitialise un effort devenu non supporté ; `mandatory` masque et refuse `none`.

### Tests & CI
- Suite complète : **440 tests** ; `blood check` et `blood lint` (0 warning) verts.
- `tools/tui_smoke.py` couvre le menu `/effort`, l'envoi de `reasoning.effort`, le refus de `none` et l'omission en mode défaut.
- Build packé 0.1.2-effort : **875 859 octets** (payload xz 875 508, brut 2 620 064), sous le plafond CI de **893 871** octets.

## [0.1.2] - 2026-12-28

OpenRouter devient l'unique fournisseur ; refonte de la TUI (outils compactés, markdown rendu, footer cache/crédits permanent) et migration complète du transport vers `curl`.

### OpenRouter & configuration
- Fournisseur unique OpenRouter en Chat Completions (`https://openrouter.ai/api/v1`, override `A1CODE_API_BASE` pour tests/miroirs), couche `HttpModel` (`src/model_http.blood`) ; suppression de `model_anthropic.blood`, `model_anthropic_tests.blood` et `model_provider.blood`.
- Clé API : `A1CODE_API_KEY` ou fichier dédié `openrouter.key` (frère de `config.toml`, écriture atomique `0600` via `/connect`, suppression réelle via `/disconnect`) ; `auth.toml` et les fournisseurs multiples ne sont plus lus.
- `/models` : catalogue chat dynamique `GET {base}/models?output_modalities=text` (modèles texte uniquement, badges `[img]`/contexte/tarif, filtre `/models img`, `refresh`), mis en cache dans `models_cache.json`.
- Crédits : `GET {base}/credits`, repli `GET {base}/key` sur 403, libellés `crédits $X` / `clé $X`, erreurs silencieuses. Lectures 100 % asynchrones (worker de crédits dédié, générations pour ignorer les réponses obsolètes, `try_send` seulement) : la boucle UI n'attend jamais le réseau.
- Sonde périodique de crédits pendant un tour : `CurlClient`/`CancelCell` dédiés, annulée en fin de tour et à la sortie de l'UI (y compris `BLOOD_THREADS=1`) ; le jeton global du transport est levé à la sortie pour annuler les GET de crédits en vol.
- **Migration depuis 0.1.1** : les clés legacy `provider`/`api_kind` de `config.toml` sont ignorées et leur `api_base` héritée est abandonnée au chargement (une `api_base` explicite sans marqueur legacy ou `A1CODE_API_BASE` reste conservée, et le modèle est gardé) ; première réécriture nettoie ces clés. Une clé OpenRouter ne peut plus être envoyée à l'ancien endpoint par `/connect` ou au démarrage. Reconnecter via `/connect` (`openrouter.key`) ou `A1CODE_API_KEY`.

### TUI & rendu
- Accueil hero compact avec mini-scorpion (5×12, masqué sur terminal trop petit), titre/modèle/chemin, composer nu `> ` avec curseur bloc et barre de statut git-branch.
- Groupes d'outils compactés par défaut : ligne `● résumé (+N/−M) ✓ · ctrl+o` ; erreurs toujours visibles ; déplié en arbre `├ / └`, max 20 branches (19 + « N de plus »), diffs max 12 lignes + `… (+N lignes)`.
- Couleurs : fond noir `#000000`, rouge sang `#D70000` ; messages utilisateur préfixés `> ` en `#D70000` gras + texte `#FF5F5F` ; réponses assistant en blanc `#FFFFFF`.
- Diffs nettoyés : pas d'en-têtes `---`/`+++`/`@@`, pas d'effet « escalier », fond vert `#102814` / rouge `#301014` pleine largeur.
- Markdown rendu sans délimiteurs : H1 rouge sang gras, H2 blanc gras, H3 accent doux gras, gras/italique/barré (imbrication bornée à 4), `CodeSpan` sur pastille `#1E1E1E`, liens `[texte](url)` → `texte (url)`, échappements `\*`, `\_`, `` \` ``, `\~`, `\\`, `\]`, `\)`, `\|` sans antislash résiduel.
- Blocs de code en cadre `╭─ lang` / `│ ` / `╰─` fond `#121212` pleine largeur ; fences `` ``` `` et `~~~` reconnues avec mémorisation du caractère et de la longueur d'ouverture (une fence interne plus courte ou d'un autre caractère reste du code) ; coloration syntaxique conservée.
- Tables GFM rendues sur le texte affiché (largeurs sans décalage), `\|` reste dans la cellule (le pipe ne coupe pas la colonne) et devient `|` y compris dans un code span inline ; règles `---`/`***`/`___` en `───` pleine largeur, listes à retrait suspendu, citations avec rail `│ ` sur les lignes wrappées.
- Footer Option 1 : à gauche `dossier (branche) · plan · notice`, à droite `cache XX% · ctx YY% · coût · crédits $Z` ; `cache` et crédits TOUJOURS présents (placeholders `cache —` / `crédits —`). Mesure en cellules terminal (`WidthMethod.Unicode`, CJK=2), troncature de la notice puis omission de `ctx`/coût, puis raccourcissement du dossier ; en terminal pathologique `cache` et crédits sont tronqués séparément (jamais l'un sacrifié pour l'autre).

### Réduction du binaire & transport
- Rapport de taille `tools/size-report.sh` et plafond bloquant dans la CI (893 871 octets compressés). Binaire packé 0.1.2 : **871 511 octets** (payload xz 871 160, brut 2 606 688), builds `build-slim.sh --pack` auto-extractible xz (filtre x86 + LZMA2 9e, cache `$XDG_CACHE_HOME/a1code`).
- Retrait du REPL `run` (`repl_loop`, couches console et helpers d'affichage associés) ; `a1code run` affiche un message invitant à utiliser la TUI ou `ask`. Le smoke CI passe par `ask --approve`.
- Transport HTTP délégué à `curl` (`src/wire.blood`) : config, en-têtes et corps passés par `stdin` (`curl -q --config -`), clé jamais dans les arguments ni sur disque, protocoles limités à `http,https`, variables d'environnement filtrées (proxy/CA/PATH). Suppression de la dépendance `pkg/http` et de TLS/crypto embarqués ; `curl` (et `xz-utils` pour le binaire compressé) devient un prérequis d'exécution.
- Revue du transport `curl` : `suppress-connect-headers` (un `401` derrière un proxy CONNECT n'est plus pris pour la réponse SSE) ; seuls les échecs avant envoi (DNS/connexion) et les statuts 408/425/429/503 sont retentés — une coupure après envoi ou un timeout ne rejoue plus le POST (fin du risque de double facturation) et `curl` absent échoue immédiatement.
- Annulation : ouverture des flux et lecture bufferisée (`execute_cancellable`/`open_cancellable`) dans un scope annulable ; `Échap` interrompt l'attente des en-têtes (jusqu'à 120 s) et `reply_streaming` lit le corps de façon annulable.
- Annulation du transport découplée des tâches parallèles : service partagé `wire.Cancel` (`CancelCell` fourni à la racine, `Échap` TUI le lève, `CurlClient` le consulte dans ses boucles de lecture). `Échap` pendant l'attente des en-têtes ou la lecture du corps fonctionne aussi avec `BLOOD_THREADS=1` (un seul thread).
- Requêtes de plus de 10 Mio : erreur explicite `RequestError.TooLarge` (limite de ligne de config curl) au lieu d'un échec générique.
- `tools/size-report.sh` ne compte plus les thunks `par_map` (36 octets, préfixe mangled commun) comme des copies de `run_turn_core` : **3 copies réelles** (cible ≤ 4). Sous-agent `task` appelé directement via `run_turn_core` avec la pile de services parente (une copie de moins, ~57 Ko bruts).
- Code mort retiré : couches `ResponsesModel`/`AnthropicModel`/`ProviderModel`, `kind_of` ; `base64_encode` déplacé dans `tui.blood` ; `StubClient`/`StubCtrl` déplacés dans `src/wire_tests.blood` (batch de tests, exclus du binaire) ; `src/toml_mini.blood` remplace `pkg/toml`.

### Commandes & ergonomie
- `/copy` et `!<commande>` portés dans la TUI (OSC 52 pour la dernière réponse assistant ; commande shell directe avec approbation sauf lecture seule, sortie dans le transcript éphémère) ; aide, menu et `USAGE` mis à jour.
- `!<commande>` interruptible dans la TUI : `tools.bash_interruptible` (processus dans son propre groupe, lecture par tranches des deux flots, sorties partielles conservées, groupe tué sur annulation/timeout) ; `Échap` interrompt, `/exit` et `Ctrl+C` ne bloquent plus. Message `commande annulée : !…`.
- Erreurs curl enrichies du stderr (première ligne bornée) : un refus de proxy CONNECT affiche désormais `CONNECT tunnel failed, response 407` au lieu du seul code 56.
- Documentation des proxys : `curl` honore `http_proxy`/`https_proxy`/`all_proxy`/`no_proxy` (minuscules), y compris pour un endpoint local sans `no_proxy`.

### Tests & CI
- Test d'intégration `CurlClient` contre un serveur local (`tools/wire_test_server.py`) : POST/en-têtes/corps, SSE, 429, retry `flaky`, coupure sans retry, timeout d'en-têtes, connexion refusée.
- `tools/proxy_smoke.py` (200 via CONNECT, 401 derrière proxy, 407 détaillé) et `tools/tui_smoke.py` (pty : `/copy`, `!cmd` approbation/interruption, `Échap` avec `BLOOD_THREADS=1`, crédits lents sans blocage du tour suivant ni de `/exit`) exécutés en CI ; dépendances de test `python3`/`openssl` documentées dans README et AGENTS.
- Suite complète : **433 tests** ; `blood check` et `blood lint` (0 warning) verts.

## [0.1.1] - 2026-12-27 (pre-alpha)

Phases 0 à 3 du plan d'évolution : outils agentiques, cache hit actif, sessions persistantes, sécurité et rollback fichiers.

### Phase 0 — socle
- `config_file.save` préserve désormais toutes les clés/sections existantes (`hook_*`, `lsp_server`, `[[mcp_servers]]`, `permissions`, `profile`, `sandbox`) ; écriture atomique.
- `auth.toml` : écriture production avec `chmod 0600` avant `rename` (`save_key_secure`/`clear_key_secure`) et avertissement si permissions trop larges.
- Hooks `pre` (`deny`/`ask`) appliqués à tous les outils, y compris `ask_user_question`, `search_tool`, `todo_write`, `task`.
- Catalogue providers étendu (6) + registre utilisateur `models.toml` (`[[models]]`).
- `rewind_session` en une seule lecture + écriture atomique.

### Phase 1 — efficacité agentique & cache
- Outils `glob` (motifs `**`, `*`, `?`, `{a,b}`, dossiers lourds ignorés) et `grep` récursif (`include`, casse, contexte, exclusion secrets/binaires).
- `edit` robuste : `replace_all`, repli CRLF/LF, tolérance espaces de fin de ligne, aperçu d'approbation aligné.
- Lots de lectures pures exécutés en parallèle (`run_turn_parallel`, ordre du journal déterministe).
- Prompt caching actif : `prompt_cache_key`, capabilities par modèle (`max_completion_tokens`, `stream_options`), **adaptateur Anthropic Messages natif** (`cache_control`, SSE, usage cache).
- Compaction structurée sur tokens réels (80 % de la fenêtre), tâches conservées, `/compact [focus]`.

### Phase 2 — vitesse, sessions persistantes & TUI
- Annulation SSE rapide (< 100 ms) via `read_body_cancellable` (jeton de scope annulé).
- MCP et LSP persistants inter-tours (`SessionProcs`, `initialize`/`didOpen` uniques, rafraîchissement si fichier modifié).
- Cache des JSON `tool_specs` par couche, `SessionLog` (`append_log`/`append_log_batch` en O(K)), cache TUI incrémental, coût estimé `$` dans la barre de statut.
- Nouvelles commandes `/diff`, `/compact`, `/init`, `/effort`, `/mode`, `/trust`, `/undo` ; historique du composer persisté.

### Phase 3 — sécurité & rollback
- Profils `/mode default|plan|auto-edit`, règles `[[permissions]]` globales et `.a1code/permissions.toml` (allow d'un dépôt ignoré tant qu'il n'est pas approuvé par `/trust` — workspaces canonicalisés en chemins absolus, deny/ask toujours actifs, sensible jamais autorisé).
- Normalisation Anthropic des tours (`user` synthétique si l'historique commence par un assistant après compaction, fusion des rôles consécutifs, blocs vides ignorés) et annulation sûre des lots de lectures parallèles (chaque `ToolRequested` reçoit son `ToolCompleted`).
- Coupe-circuit anti-boucle sûr en lot : un arrêt (`fail_streak` ou stationnarité) émet d'abord le résultat de chaque appel déjà demandé, et le rappel anti-boucle n'est injecté qu'après le dernier résultat d'outil de la réponse (lot parallèle et chemin séquentiel).
- `/rewind <seq> --files` et `/undo` : restauration des checkpoints en ordre inverse.
- Sandbox `bwrap` optionnelle (`sandbox = "off"|"auto"|"strict"`), `bash shell:true` toujours soumis à approbation.

### Correctif de sécurité
- Un hook qui répond sans lire son entrée n'est plus ignoré (un `deny` pouvait être perdu) et ne tue plus le processus par SIGPIPE.

### Distribution
- La release fournit par défaut le binaire auto-extractible compressé au maximum (`xz`, filtre x86 + LZMA2 `9e`) ; variante non compressée disponible à part.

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
