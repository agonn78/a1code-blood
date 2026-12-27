# AGENTS.md — a1code

Harness d'agent de code en **Blood** (un seul binaire natif autonome ; `curl` — et
`xz-utils` pour le binaire compressé — est requis à l'exécution pour le transport HTTP/TLS).
Ce fichier est la passation pour tout agent/humain qui reprend le projet sur une autre
machine. Le README public fait foi pour l'usage ; ce fichier couvre l'architecture, les
invariants et le workflow de développement.

## État du dépôt

- GitHub : `agonn78/a1code-blood` (le dossier local peut porter un autre nom).
- Version courante : **0.1.1** (pre-alpha, Phases 0–3 du plan d'évolution).
- Compilateur épinglé : **Blood 0.0.22** (voir § Installation).
- Docs locaux NON versionnés (présents seulement sur la machine d'origine, dans
  `.gitignore`) : `DESIGN.md` (conception du harness), `PLAN.md`, `FEATURES.md`
  (triage des idées empruntées à d'autres agents de code). Ne pas les commiter.

## Installation (machine neuve, Linux/WSL2)

```sh
sudo apt-get update && sudo apt-get install -y clang lld   # clang 16+, ld.lld requis
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh
sh install.sh --version 0.0.22
export PATH="$HOME/.blood/bin:$PATH"
```

- Dev sous **WSL2 Ubuntu 24.04** uniquement (Blood n'a pas de binaire Windows publié).
- Prérequis runtime : `curl` (et `xz-utils` pour le binaire compressé). Tests/smokes :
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
  interruption, Échap avec `BLOOD_THREADS=1`).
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
model_provider.blood ProviderModel : aiguillage unique Chat/Responses/Anthropic selon cfg.api_kind
model_http.blood  Chat Completions + Responses (SSE pull, cache keys, lecture annulable, helpers communs)
model_anthropic.blood Anthropic Messages (SSE, cache_control, tool_use)
wire.blood        Transport HTTP minimal : client curl (config/corps par stdin), service Cancel partagé
wire_tests.blood  StubClient/StubCtrl + tests wire, dont CurlClient contre un serveur local (hors build)
tools.blood       16 outils + ToolSpec (source de vérité) + checkpoints + sandbox bwrap + MCP/LSP stdio
policy.blood      Allow/Ask/Deny, motifs sensibles, profils Default/AutoEdit, règles déclaratives
prompt.blood      Prompt système : BASE + environnement (cwd, git durci) + outils + AGENTS.md + skills
skills.blood      Découverte SKILL.md (projet + utilisateur), index injecté au prompt
config.blood      Config runtime : modèle, base, api_kind, session_id, effort
config_file.blood Config persistante TOML via toml_mini (modèle/base/provider/profil/sandbox/permissions) + resolve()
toml_mini.blood   PUR : mini parseur TOML (remplace pkg/toml)
auth.blood        Providers prédéfinis (OpenCode Zen, Ollama local) + clés dans auth.toml séparé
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
  journalisés ni affichés en contenu — seul un signal « Thinking… » transite.
- **Sécurité** : `policy.decide_in` est l'unique lieu de décision ; `Deny` (écriture sur
  chemin sensible) court-circuite tout, y compris l'approbation auto. Les grants
  « toujours » sont en mémoire de **session UI uniquement** (clés outil+chemin, argv exact
  pour `bash`), jamais persistés ; le journal garde chaque `ApprovalDecided`.
  La clé API ne va **jamais** dans `config.toml` : uniquement `auth.toml` (créé via
  `/connect`, effaçable via `/disconnect`) ou l'environnement. L'env des sous-processus
  `bash` est filtré (`*_API_KEY` retirées).
- **Chemin chaud** : `read_file` borné (2000 lignes/64 Ko), sorties d'outils tronquées,
  diffs bornés (60 lignes, élagage préfixe/suffixe — pas de LCS), compaction à
  24 000 caractères de contexte hors message système. Toute nouvelle fonctionnalité
  doit rester bornée et le prouver par un test.
- **Anti-boucle** : 3 échecs d'outils identiques consécutifs arrêtent le tour
  (`TurnFinished{boucle}`) ; les deltas ne sont journalisés que pour une réponse texte
  finale (les pseudo-tool-calls textuels ne polluent plus le transcript).
- **Protocole modèle** : une couche unique `ProviderModel` derrière les mêmes ports —
  Chat Completions (Zen, Ollama, llama-server, tout endpoint compatible), Responses
  (`api_kind == "responses"`) et Anthropic Messages (`api_kind == "anthropic"`),
  choisis par `/models` et persistés dans `config.toml`. Le catalogue `/models` est un **registre local**
  (`auth.model_catalog`, specs ajoutées une par une : fenêtre de contexte +
  plafond de sortie, qui pilotent compaction/jauge/`max_tokens`) — aucun
  appel `GET /models` au fournisseur. Les autres `api_kind` sont refusés
  à la sélection. Les 429/503 sont retentés avec backoff + `Retry-After` via
  `execute_with_retry`/`open_stream_with_retry` (`model_http`), sur le transport `curl` (`wire.blood`). L'extracteur de tool-calls textuels
  (fence JSON, `<tool_call>`, `<tools>`, `<function/>`, JSON nu intégral) est un repli
  gardé par les noms de `tool_specs()` — ne pas l'élargir sans garde-fou équivalent.
- **TUI** : `pkg/tui` uniquement (widgets kit, spans, flex natif) — style
  minimaliste façon `typ0` (header 1 ligne, rail `┃ `, groupes d'outils
  `● / ├ / └`, menu unique entre deux règles `─`, composer nu sans boîte,
  barre de statut 1 ligne, `tick_ms: 500`, cache unique des rangées).
  `Env` n'est pas shareable à travers un `fork` : le worker reçoit un `Env.Snapshot`.
- **Pré-alpha** : Blood 0.0.22 n'a pas de compat descendante ; épingler la version dans
  la CI et `package.lock`. Zéro code mort : un helper public sans appelant production
  fait échouer le lint (`unwired_export` est un warning bloquant).

## Endpoints de test locaux

- **Stub SSE de CI** : `tools/ci_stub_server.py` (127.0.0.1:11499) — le smoke e2e
  du workflow pilote `ask` contre lui.
- **Ollama** : `ollama serve` sur 127.0.0.1:11434, modèle `qwen2.5-coder:7b`,
  `A1CODE_API_BASE=http://localhost:11434/v1`, aucune clé requise.
- **llama-server** : GGUF sous `~/models/`, `--jinja` requis pour les outils ;
  sert les mêmes formes (utilisé pour la validation initiale, Ollama l'a remplacé).
- Config de test rapide : `A1CODE_MODEL=<id exact vu dans /v1/models>`.

## Reste à faire (ordre indicatif)

1. Validation en réel des endpoints Responses (`/v1/responses` Zen/OpenAI) et
   Anthropic Messages (`/v1/messages`), y compris cache hit et usage.
2. Sandbox `bwrap` : masquer les secrets utilisateur dans `$HOME` (`.ssh`,
   `.aws`, etc.) en plus du réseau coupé et du workspace en écriture.
3. Évaluations reproductibles (`evals/`) : succès, tours moyens, cache hit,
   tokens et latence sur des tâches de code réelles.
