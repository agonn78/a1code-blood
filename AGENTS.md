# AGENTS.md — a1code

Harness d'agent de code en **Blood** (un seul binaire natif autonome ; `curl` — et
`xz-utils` pour le binaire compressé — est requis à l'exécution pour le transport HTTP/TLS).
Ce fichier est la passation pour tout agent/humain qui reprend le projet sur une autre
machine. Le README public fait foi pour l'usage ; ce fichier couvre l'architecture, les
invariants et le workflow de développement.

## État du dépôt

- GitHub : `agonn78/a1code-blood` (le dossier local peut porter un autre nom).
- Version courante : **0.1.5** (Blood 0.0.26, OpenRouter unique, **A1 Runtime** Lots 0–8 & **Code Mode** opt-in `code_mode` / `ask --code-mode`, streaming live des événements d'outils (`a1code.agent.EventSink`, `Msg.TurnEvent`, outils en cours) et des sous-outils `SubTool*` pendant la VM `execute` (`sub_tool_event_of`, `SubToolEventSink`, `bridge_call_live`, boucle post-VM en `emit` sans doublon), TUI épurée (accueil mini-scorpion corail 4 lignes, bordures `#555555`, footer sans pilules sur l'accueil, retrait des séparateurs `───` du transcript, cartes d'outils individuelles 2 lignes avec verbes français, résumés exacts, cartes diff, aperçu déplié borné, zones cliquables et plafond 20 cartes), compaction illimitée en tokens et repliable `▸ Compacté (xxx tokens IN / xx tokens out)` avec seuil 85 % et garde anti-rafale, prompt de compaction en 8 sections, sous-agents illimités (`subagent_max_turns = 0`, y compris `explore`) multi-lignes cliquables avec contexte indépendant et notification compacte 1 ligne `✓/✗ <nom> · terminé/échec`, mémoire persistante Markdown `memory.blood` (16 Ko), skills `.agents/skills` avec `activate_skill`, `allowed-tools`, mentions quotées et `@skill:<nom>`, rôles d'agents Markdown et verrous de fichiers, `next_steps` et `volatile_context`, snapshot `/side` lecture seule (`side_qa.blood`), formulaires multi-questions et plafond budgétaire interactif (`cost_guard.blood`, `cost_limit_usd`), `/effort` selon le modèle, images/presse-papiers (dimensions PNG/GIF/JPEG, redimensionnement, aperçu ANSI, collage clavier/souris), `/web`, outils `patch_file` transactionnel et `ReadGuard`, journal de modifications conflit-safe (`changes.blood`), MCP direct/LSP multi-serveurs, coloration syntaxique éditoriale (lexeur stateful, `CodeLang.Diff`, cellules terminal, palette canonique WCAG), rendu Mermaid ASCII et visionneuse de diff (`diff-view`, `render-diagram`), mode `ask --stream-json`, `a1code review`, `update --check`, repli des longs collages et recherche d'historique (`tui_input.blood`), durcissement `policy`/`secrets`/`bwrap`/`git` et résilience HTTP (`Retry-After-ms`, quota, `cache_control` éphémère, retry SSE transitoire avant sortie, repli OpenRouter `allow_fallbacks`/`fallback_models`, contexte de reprise `reprend`), suivi live et vue session lecture seule, wildcard de session « toujours » (`*`), `/thinking [on|off]` en temps réel jamais journalisé, gestion `X-Should-Retry`/`X-RateLimit-*` sur HTTP 429 OpenRouter, et padding global ; saut de ligne `Shift+Enter`/`Alt+Enter`/`Ctrl+J`/LF).
- Compilateur épinglé : **Blood 0.0.26** (voir § Installation).
- Docs locaux NON versionnés (présents seulement sur la machine d'origine, dans
  `.gitignore`) : `DESIGN.md` (conception du harness), `PLAN.md`, `FEATURES.md`
  (triage des idées empruntées à d'autres agents de code). Ne pas les commiter.

## Installation (machine neuve, Linux/WSL2)

```sh
sudo apt-get update && sudo apt-get install -y clang lld   # clang 16+, ld.lld requis
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh
sh install.sh --version 0.0.26
export PATH="$HOME/.blood/bin:$PATH"
```

- Dev sous **WSL2 Ubuntu 24.04** uniquement (Blood n'a pas de binaire Windows publié).
- Prérequis runtime : `curl` ≥ 7.82.0 (`--json` pour les gros corps JSON ; et `xz-utils` pour le binaire compressé). Tests/smokes :
  `python3` (serveur local éphémère du test d'intégration `CurlClient` et smokes TUI/proxy)
  et `openssl` (smoke proxy/TLS).
- **Le store Blood refuse les montages `/mnt/c`** (métadonnées 9p) : travailler dans le
  système de fichiers Linux (`~/a1code-blood`), le clone Windows sert uniquement au git.
- Skill Blood pour agents de code : `~/.config/opencode/skills/blood/SKILL.md`
  (source : repo `anomalyco/blood`, dossier `skills/blood/`) — à lire avant tout code.

## Workflow de développement

```sh
blood pkg lock                 # après tout changement de dépendances (package.blood)
blood test                     # suite complète, hors-ligne (services doublés ; serveur local python3)
blood check                    # types, ownership, effets
blood lint                     # gate bloquant sur les warnings (les advice ne bloquent pas)
blood build a1code.main -o a1code
```

- Boucle interne : `blood test` sur le fichier ciblé (`blood test src/<fichier>.blood`),
  puis suite complète avant commit. `blood check` + `blood lint` avant push.
- CI GitHub Actions (`.github/workflows/ci.yml`) : mêmes étapes, lint bloquant, plus
  `tools/proxy_smoke.py` (proxy/TLS curl) et `tools/tui_smoke.py` (pty : /copy, !cmd,
  interruption, Échap avec `BLOOD_THREADS=1`, images 2×4 Mio, grille d'écran pour le
  rendu différentiel, `/connect` en échec qui reprend la file). Un seul build Blood
  via `tools/build-slim.sh --pack --raw-out` fournit le brut aux smokes et le packé
  à `--version` (même principe en release) ; les tailles sont mesurées à titre informatif.
  Release (`.github/workflows/release.yml`) : uniquement sur tag `v*` — ne pas taguer
  sans consigne explicite.
--pattern subagents : copies WSL isolées (`~/ewan-work-<lane>`) par chantier parallèle,
  fichiers disjoints, recopie finale dans le clone Windows, intégration + gate par
  l'agent principal. Le store Blood d'une copie est indépendant par dossier.
- Version à bumper le moment venu : `package.blood` (`version:`) **et** `pub const VERSION`
  dans `src/main.blood` — les deux ensemble, puis `blood pkg lock`.

## Architecture

```
main.blood        CLI + modes ask/chat + commandes de session (TUI), persistance
tui.blood         TUI minimaliste façon typ0 (pkg/tui) : worker fork, menu unique, approval/question inline, cache unique
tui_input.blood   PUR : textarea multiligne, keymap chord->commande, filtre palette
tui_style.blood   PUR : tons/span, classification diff contextuelle, wrap_spans, surlignage code
agent.blood       Machine à états du tour (run_turn), dispatch outils, grants, compaction
events.blood      Événements du journal + projection d'état (transcript, history, tours)
store.blood       Journal JSONL : load / append incrémental / load_prefix
model.blood       Ports Model + StreamingModel + StreamingPull(PullChunk) + Scripted (tests)
model_http.blood  HttpModel OpenRouter (Chat Completions SSE, /models + cache, /credits, helpers)
image_input.blood Validation images (signatures/plafonds/Base64), /image et lecture presse-papiers (WSL PowerShell, wl-paste/xclip)
wire.blood        Transport HTTP minimal : client curl GET/POST (config/corps par stdin), service Cancel partagé
wire_tests.blood  StubClient/StubCtrl + tests wire, dont CurlClient contre un serveur local (hors build)
tools.blood       16 outils + ToolSpec (source de vérité) + checkpoints + sandbox bwrap + MCP/LSP stdio
policy.blood      Allow/Ask/Deny, motifs sensibles, profils Default/AutoEdit, règles déclaratives
prompt.blood      Prompt système : BASE + environnement (cwd, git durci) + outils + AGENTS.md + skills
skills.blood      Découverte SKILL.md (projet + utilisateur), index injecté au prompt
config.blood      Config runtime : modèle, base (défaut OpenRouter), session_id, effort
config_file.blood Config persistante TOML via toml_mini (modèle/base/profil/sandbox/permissions/fallback routing) + resolve()
toml_mini.blood   PUR : mini parseur TOML (remplace pkg/toml)
auth.blood        Clé OpenRouter dans openrouter.key (0600 atomique) + A1CODE_API_KEY
chat.blood        Type de message du protocole (ApiMessage + ToolCall)
```

Frontières : le cœur (`events`, `agent`, `policy`, modules purs `tui_*`) ne fait **aucune
I/O directe** ; tout effet passe par des services Blood déclarés en `needs { … }`
(`wire.Client`, `StreamingPull`, `Approvals`, `DeltaSink`, `std.sys.Fs/Process/Env/Stdio`).
Les tests remplacent ces services (`Scripted`, `MemFs`, `Env.Empty/Fixed`, `StubClient`,
`Stdio.Capture`) : la suite entière tourne hors-ligne. Un test d'intégration réel
(`wire_tests.blood`) lance `tools/wire_test_server.py` sur `127.0.0.1` pour valider `CurlClient`.

## Invariants à ne pas casser

- **Journal = source de vérité.** `.a1code/session.jsonl` (une ligne JSON par événement,
  `seq` assigné par `store.append`). L'état est une projection (`events.project`) ;
  reprise, `/rewind` (préfixe) et archivage (`/new` → `session-<n>.jsonl`) en découlent.
  Jamais d'état autoritaire hors du journal. Les deltas `thinking` ne sont JAMAIS
  journalisés ; leur texte peut être affiché en direct en mémoire uniquement via
  `/thinking on` (`show_thinking = true`, opt-in `config.toml`) en gris discret,
  avec l'indicateur `Thought for X.Y sec` en fin de raisonnement.
- **Sécurité** : `policy.decide_in`/`decide_with_config` est l'unique lieu de décision ;
  `Deny` (écriture sur chemin sensible, `.env`, `.ssh`, `.key`, `.pem`…) court-circuite
  tout, y compris l'approbation auto. Les grants « toujours » sont en mémoire de
  **session UI uniquement**, jamais persistés ; le journal garde chaque
  `ApprovalDecided`. Le choix `2`/`a` (« Toujours ») pousse le wildcard de session
  `"*"` dans `TuiApprovals` : toute demande d'approbation passe ensuite sans
  re-prompter (`bash`, `shell=true`, `python3`, `curl`, `read_file`, `edit`,
  `write_file`, `grep`, `glob`, sous-agents…), **hors** `Deny` sensibles qui restent
  bloqués en amont par la policy. Une notice « autorisation de session activée (hors
  écritures sensibles) » confirme le choix. Les libellés/portées historiques
  (`grant_key`/`grant_scope_label`) restent privés et testés.
  L'invite affiche `2  Toujours (session : tout autoriser hors sensibles)` et
  `draw_approval` assainit via `terminal.push_sanitized`/`text_untrusted` le nom
  d'outil (tronqué), le résumé, le diff et les options ;
  `pending_tool`/`pending_path`/`pending_args` sont vidés à la clôture de
  l'approbation.
  La clé API ne va **jamais** dans `config.toml` : uniquement `openrouter.key` (créé via
  `/connect`, effaçable via `/disconnect`) ou l'environnement `A1CODE_API_KEY`. L'env des sous-processus
  `bash` est filtré (`*_API_KEY` retirées).
- **Chemin chaud** : `read_file` borné (2000 lignes/64 Ko), sorties d'outils tronquées,
  diffs bornés (60 lignes, élagage préfixe/suffixe — pas de LCS), compaction déclenchée
  à 24 000 caractères de contexte hors message système ; le résumé du modèle n'est
  jamais tronqué et n'a pas de limite de tokens (`tokens_in`/`tokens_out` rapportés
  dans `ContextCompacted`, rétrocompatibles). Toute nouvelle fonctionnalité doit
  rester bornée et le prouver par un test (hors résumé de compaction, volontairement
  non plafonné).
- **Anti-boucle** : 3 échecs d'outils identiques consécutifs arrêtent le tour
  (`TurnFinished{boucle}`) ; les deltas ne sont journalisés que pour une réponse texte
  finale (les pseudo-tool-calls textuels ne polluent plus le transcript).
- **Sous-agents** : `subagent_max_turns = 0` par défaut = tours illimités pour tous
  les sous-agents (y compris `explore`), sans clamp `1..=50` ; ils restent protégés
  par l'anti-boucle, `CancelToken`/Échap et l'auto-compaction.
- **Protocole modèle** : OpenRouter est l'unique fournisseur — couche unique `HttpModel`
  (`model_http`) en Chat Completions (`{base}/chat/completions`, défaut
  `https://openrouter.ai/api/v1`). Le catalogue `/models` est dynamique :
  `GET /api/v1/models?output_modalities=text` (modèles chat uniquement, badges
  `[img]`/contexte/tarif, filtre `img`, `refresh`) mis en cache dans
  `models_cache.json` (fenêtre/plafond/tarifs pilotent compaction, jauge et coût).
  Les métadonnées `reasoning` du catalogue sont conservées (`supported_efforts`
  dans l'ordre, `null` = tous les niveaux passerelle, champ absent = non réglable,
  `mandatory` interdit `none`) ; un ancien cache sans métadonnées invite à
  `/models refresh`. `/effort` sans argument ouvre le menu des niveaux du modèle
  (+ `défaut` qui omet `reasoning`), `/effort <niveau>` valide contre le modèle,
  le choix est remis au défaut au changement de modèle, et les requêtes
  Chat Completions envoient `reasoning: {effort: ...}` seulement si un effort
  explicite est sélectionné (`Config.effort`).
  Le solde est lu via `GET /api/v1/credits` (repli `GET /api/v1/key` sur 403) au
  démarrage, après `/connect`/`/key`/`/base`, en fin de tour et périodiquement pendant
  un tour ; affiché dans le footer. Ces lectures sont asynchrones (worker d'arrière-plan
  partagé crédits/presse-papiers, sonde périodique avec `CurlClient`/`CancelCell` dédiés
  annulée en fin de tour et à la sortie, jamais bloquante pour la boucle UI ni pour le
  worker de tour).
  Migration 0.1.1 : `provider`/`api_kind` legacy sont ignorés et leur `api_base`
  héritée abandonnée au chargement (seule une `api_base` explicite sans marqueur
  legacy ou `A1CODE_API_BASE` est conservée) ; reconnecter OpenRouter via `/connect`
  (`openrouter.key`, `auth.toml` n'est plus lu). Les 429/503 sont retentés avec backoff +
  `Retry-After` via `execute_with_retry`/`open_stream_with_retry_from` (`model_http`), sur
  le transport `curl` (`wire.blood`, GET et POST).
  Retry SSE transitoire : `open_stream_with_retry_from` partage un budget de 4 tentatives
  (`MAX_STREAM_RETRIES = 3`, compteur `stream_attempt` conservé dans `PullHttpStream`)
  entre l'ouverture et la lecture du flux. Les erreurs SSE/gateway transitoires
  (`502`/`provider_unavailable`, `503`/`504`/`500`/`408`/`425`/`429` hors quota) sont
  retentées avant toute sortie texte/outil, gardées par le réel
  `!acc.saw_text_delta && !acc.saw_tool_fragment` (le `StreamGuard` est supprimé) ;
  annulation Échap respectée, message final invitant à « reprend » après épuisement,
  `BadResponse` conservé après sortie partielle ou erreur fatale (`{"message":"boom"}`,
  erreurs client/quota).
  Contexte de reprise : `State.last_turn_finished` (`events.blood`, faux après
  `UserPrompt`/outils, vrai sur `TurnFinished`/`SessionStarted`) ; dans `agent.blood`,
  `is_resume_prompt`, `has_progress_since_last_user` et `apply_resume_context`
  enrichissent uniquement les `messages` envoyés au modèle (jamais le journal) quand un
  court mot de reprise (« reprend », « continue »…) suit un tour interrompu.
  Fallback routing & fallback models OpenRouter : `allow_fallbacks: bool = true` et
  `fallback_models: Vec<str> = []` (3 secours dédupliqués max, 4 modèles au total),
  clés `config.toml` et env `A1CODE_ALLOW_FALLBACKS` / `A1CODE_FALLBACK_MODELS`
  (priorité env > fichier > défauts). Émis uniquement sur la base globale exacte
  `https://openrouter.ai/api/v1` via `"models":[primaire,...]` et
  `"provider":{"allow_fallbacks":...}`, jamais `"fallbacks"`.
  L'extracteur de tool-calls textuels
  (fence JSON, `<tool_call>`, `<tools>`, `<function/>`, JSON nu intégral) est un repli
  gardé par les noms de `tool_specs()` — ne pas l'élargir sans garde-fou équivalent.
  Images : `/image <chemin>` ou collage `Alt+V` / `/paste-image` (presse-papiers lu
  hors boucle UI par un worker dédié, canal borné séparé des crédits ; WSL
  `powershell.exe -STA` -> PNG, Linux `wl-paste`/`xclip`, timeout 4 s). Validation
  par signature PNG/JPEG/WebP/GIF (`image_input`) et plafonds 4 images / 4 Mio par
  image / 8 Mio cumulés ; capacité du modèle via `ModelInfo.supports_image` +
  `image_capability_known` + provenance `ModelInfo.catalog_base` (base API
  normalisée enregistrée avec le catalogue ; un ancien cache reste lisible mais sa
  capacité image est inconnue ; `/base` invalide la fiche active ; `/models refresh`
  la met à jour depuis la réponse reçue même si le cache disque échoue, et un
  catalogue reçu vide fait autorité sur l'ancienne fiche disque ; modèle texte ou
  capacité inconnue -> refus sans POST, brouillon et pièces conservés).
  Requêtes Chat Completions : message `user` en `content` multipart, texte puis
  parties `image_url` (`data:<mime>;base64,…`) ; messages texte inchangés. Un corps
  JSON dépassant une ligne de config curl (deux images de 4 Mio) part en directives
  `json` fragmentées sur stdin (frontières UTF-8, aucun fragment ne commence par
  `@`), concaténées par curl en un seul POST (curl >= 7.82.0). Les images ne vivent
  que pendant le tour (réinjectées dans la compaction, retirées de `state.history`
  par le wrapper sans recopie si le tour n'a pas d'image) ; le journal ne garde que
  les libellés (`UserPrompt.image_note`), jamais le Base64. Une capture porte un
  identifiant (résultat obsolète ignoré après Échap/abandon), Entrée est bloquée
  tant que la capture du brouillon courant est en cours, le résultat est remis par
  `Sink.send` fiable et l'inbox est fermée avant de joindre les workers ; les
  requêtes annulées/remplacées sont ignorées, le sous-processus en cours est
  interrompu (Échap/sortie), la sortie `stdout` est plafonnée avant accumulation,
  un canal fermé ne draine plus les entrées en attente, et après EOF de `stdout`
  la boucle attend directement le processus (`wait_within`) sans rappeler
  `read_stdout_within` à chaque cycle.
  Le mode clé (`/connect` sans argument) met le brouillon de côté puis le restaure,
  et met la file en pause (`queue_can_drain`) jusqu'à la sortie du mode clé. La
  file reprend à toute sortie du mode clé (Entrée avec clé valide, Échap, ou échec
  « erreur : clé API requise » d'un `/connect` vide) : choix explicite de ne pas
  bloquer les messages en attente après un échec de connexion ; une notice
  d'erreur/avertissement posée par `/connect` est conservée après la reprise si
  le lancement suivant n'en pose pas d'autre. `/connect <clé>`
  consomme le composer (`consume = true`), une commande différée le laisse intact.
  Web : `/web [on|off]` (opt-in) ajoute via `chat_tools_json_for` les server tools
  OpenRouter `openrouter:web_search` et `openrouter:web_fetch` (moteur `exa`,
  plafonds `max_results: 5`, `max_total_results: 15`, `max_uses: 5`,
  `max_content_tokens: 20000`) au tableau `tools` de Chat Completions ; ils sont
  envoyés uniquement si la base est l'OpenRouter global
  (`https://openrouter.ai/api/v1`), refusés sur les bases régionales/locales, et
  `/base` les désactive. Outils Beta facturés par OpenRouter en plus des tokens,
  non persistés entre lancements (rappelé par la notice d'activation et `/help`) ;
  la comparaison de base est exacte et sensible à la casse (fail-closed).
  Le drainage de la file ne dépend pas d'une capture en cours, envoie directement
  sans écraser `app.input`/`app.images`, exécute les commandes locales (`/…`, `!cmd`,
  `exit`/`quit`) sans réinjecter leur texte ni consommer les images, ne retire le
  premier élément qu'après acceptation (retrait en place) et ne laisse pas un
  nouveau message dépasser une file bloquée (reprise après changement de modèle
  ou `/models refresh`). La file est rattachée à l'époque de sa session : une
  reprise, `/new`, `undo`/`rewind` ou `/cd` la vide avec une notice, et aucune
  entrée obsolète n'est drainée dans une autre session. `/queue [pop]` affiche la
  file ou restaure sa tête dans le brouillon sans écraser une saisie non vide.
  Le collage via `Ctrl+P` préserve le brouillon.
- **TUI** : `pkg/tui` uniquement (widgets kit, spans, flex natif) — style
  minimaliste façon `typ0` (header 1 ligne, groupes d'outils compactés par défaut
  `● résumé ✓ · ctrl+o`, arbre `├ / └` et diffs pleine largeur via `Ctrl+O` /
  `/details`, erreurs toujours visibles, menu unique entre deux règles `─`,
  composer nu sans boîte, barre de statut 1 ligne, `tick_ms: 500`, cache unique
  des rangées). Padding global du rendu (`ui_padding`) : 2 colonnes et 1 ligne,
  replié à zéro sous 24×10 cellules ; les racines `v.col` portent
  `padding: pad` et tout le rendu travaille dans les dimensions intérieures
  (`term_w`/`term_h`), règles et fonds calés sur la largeur intérieure.
  Messages utilisateur en rouge `#FF5F5F`, réponses modèle en blanc
  pur `#FFFFFF`. Markdown rendu sans délimiteurs (`styled_markdown_line` :
  titres H1 rouge sang / H2 blanc / H3 accent, `**`/`__`/`*`/`_`/`~~`/backticks/
  `[texte](url)` → `texte (url)`, échappements, `~~~` et ```` ``` ```` en bloc
  de code cadre `╭─ lang` / `│ ` / `╰─` fond `#121212` pleine largeur, règles
  `---`/`***`/`___` en `───` pleine largeur, `styled_line` conservé pour les
  diffs). Footer : `cache XX%` (ou `cache —`) et crédits (ou `crédits —`)
  TOUJOURS présents à droite, jamais remplacés par notice/file ; la notice est
  à gauche après `dossier (branche) · plan`, tronquée d'abord, puis `ctx`/coût
  optionnels ; seuls `cache` + crédits survivent à un terminal étroit.
  Images en attente affichées sous la saisie (`[Image 1 · PNG · …]`) et retirables
  par `/image remove <n>` ; `Alt+V` fonctionne aussi pendant un tour. Les pièces
  suivent leur prompt dans la file d'attente (`QueuedPrompt`).
  TUI **mouse-friendly** partout (les raccourcis clavier restent) : bloc de compaction
  replié par défaut `▸ Compacté (xxx tokens IN / xx tokens out)` dépliable/repliable au
  clic (Markdown complet dans son propre bloc), séparateurs horizontaux discrets `─`
  pour aérer compaction et groupes d'action (`edit`, `write_file`, lectures, `bash`,
  `task`), sous-agents multi-lignes cliquables (1 ligne par sous-agent, plafond 8 +
  `(+N autres)` cliquable, visibles même en arrière-plan, clic ouvre la vue session
  lecture seule avec `[← Retour]`/`[Annuler]` cliquables), approbation cliquable
  (`1/2/3`), options `ask_user_question`, items de menus (clic dehors = fermer), aide
  `/help`, pilules du footer (`/models`, `/effort`, `/thinking`, `/web`, `/subagents`,
  `/queue`, `/help`) et pièces jointes.
  `Env` n'est pas shareable à travers un `fork` : le worker reçoit un `Env.Snapshot`.
- **Pré-alpha** : Blood 0.0.26 n'a pas de compat descendante ; épingler la version dans
  la CI et `package.lock`. Zéro code mort : un helper public sans appelant production
  fait échouer le lint (`unwired_export` est un warning bloquant).

## Endpoints de test locaux

- **Stub SSE de CI** : `tools/ci_stub_server.py` (127.0.0.1:11499) — le smoke e2e
  du workflow pilote `ask` contre lui.
- **Serveur local** : `A1CODE_API_BASE=http://localhost:11434/v1` reste un override
  possible pour tests/miroir (le défaut est OpenRouter).
- Config de test rapide : `A1CODE_MODEL=<id OpenRouter>`.

## Reste à faire (ordre indicatif)

1. Sandbox `bwrap` : masquer les secrets utilisateur dans `$HOME` (`.ssh`,
   `.aws`, etc.) en plus du réseau coupé et du workspace en écriture.
2. Évaluations reproductibles (`evals/`) : succès, tours moyens, cache hit,
   tokens et latence sur des tâches de code réelles.
