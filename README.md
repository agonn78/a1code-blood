<div align="center">

<!-- Logo épinglé au commit qui l'a introduit (URL absolue : contourne le cache d'images de GitHub). À mettre à jour à chaque nouveau logo. -->
<img src="https://raw.githubusercontent.com/agonn78/a1code-blood/5fecfa886b76eb1ddb56ec80e96b84d7b0bbb234/assets/logo.png" alt="a1code" width="460">

# a1code

**Un harness d'agent de code en [Blood](https://github.com/anomalyco/blood), conçu from scratch.**

Boucle agent en streaming, outils fichiers/shell sous permissions, journal de session événementiel —
un seul binaire natif autonome, sans bibliothèque à embarquer — seul `curl` est requis à l'exécution pour le transport HTTP.

[![CI](https://github.com/agonn78/a1code-blood/actions/workflows/ci.yml/badge.svg)](https://github.com/agonn78/a1code-blood/actions/workflows/ci.yml)
![Blood](https://img.shields.io/badge/Blood-0.0.22-8b0000)
![License](https://img.shields.io/badge/License-Apache--2.0-blue)

</div>

> ⚠️ Blood est en pré-alpha (0.x, sans compatibilité descendante avant 1.0). Le transport
> HTTP/TLS est délégué à `curl` (paquet système). `a1code` est un outil de développement
> personnel : ne l'utilisez pas en production, et ne transmettez une clé API qu'à un
> endpoint en `https://`.

## Fonctionnalités

- **Boucle agent** — machine à états bornée (25 tours max par prompt) : le modèle peut
  enchaîner des appels d'outils, approuvés un à un, jusqu'à sa réponse finale.
- **Streaming SSE** — les réponses du modèle arrivent en deltas ; les `tool_calls` sont
  assemblés par index. Les phases de raisonnement sont signalées (« Thinking… »)
  sans jamais en montrer le contenu. Le port `Model` est interchangeable (local ou distant).
- **Outils** — `read_file`, `write_file`, `edit` (`replace_all`, tolérance CRLF/espaces), `list_dir`, `grep` (récursif, `include`, casse, contexte), `glob`, `bash` (argv ou `shell:true` toujours approuvé), `todo_write`, `task`, `ask_user_question`, `search_tool`/`use_tool` (MCP), `lsp` (serveur persistant), `job_poll`/`job_list`/`job_kill` (voir le tableau ci-dessous).
- **Permissions** — politique centrale (`Allow`/`Ask`/`Deny`) + profils `/mode default|plan|auto-edit` + règles déclaratives `[[permissions]]` (globales et `.a1code/permissions.toml`, les `allow` d'un dépôt n'étant actifs qu'après `/trust`). Les chemins sensibles ne s'écrivent jamais, toute règle `deny` prime, et une écriture hors workspace n'est jamais auto-autorisée.
- **OpenRouter** — fournisseur unique en Chat Completions (`https://openrouter.ai/api/v1`), catalogue chat dynamique `/models` (`GET /api/v1/models?output_modalities=text`, badges `[img]`/contexte/tarif, filtre `/models img`, cache disque) et solde de crédits en direct (`GET /api/v1/credits`, repli `GET /api/v1/key`, affiché dans le footer). Clé dans `openrouter.key` (0600 atomique) ou `A1CODE_API_KEY`. Les métadonnées `reasoning` du catalogue alimentent `/effort` (menu des `supported_efforts` du modèle, `reasoning.effort` envoyé dans les requêtes ; `mandatory` interdit `none`).
- **Web (TUI)** — `/web on` active les server tools OpenRouter exécutés côté serveur : `openrouter:web_search` (moteur **Exa**, 5 résultats max, 15 résultats cumulés, 5 recherches max) et `openrouter:web_fetch` (moteur **Exa**, 5 fetches max, contenu plafonné à 20 000 tokens). Désactivés par défaut, ils ne sont envoyés que sur la base OpenRouter globale (`https://openrouter.ai/api/v1`) : les bases régionales (`eu.`/`us.`) ou personnalisées sont refusées, et `/base` les désactive. Outils Beta facturés par OpenRouter en plus des tokens.
- **Images (TUI)** — coller une capture du presse-papiers avec **`Alt+V`** (ou `/paste-image`) ou joindre un fichier local avec **`/image <chemin>`** ; retrait par `/image remove <n>`. Les pièces s'affichent sous le brouillon (`[Image 1 · PNG · 420 Kio]`) et suivent le message, y compris en file d'attente pendant une réponse ; `/queue [pop]` affiche la file ou restaure sa tête dans le brouillon. Formats PNG, JPEG, WebP et GIF (signature binaire), plafonds **4 images**, **4 Mio par image**, **8 Mio au total**. La capacité image du modèle courant vient de `architecture.input_modalities` du catalogue, liée à l'identifiant du modèle **et** à la base API active (`/models refresh` si elle est inconnue ou après `/base`) ; un modèle texte refuse l'envoi sans POST et conserve le brouillon. Envoi Chat Completions en `content` multi-parties : texte puis parties `image_url` avec data URL Base64. L'image reste en mémoire pendant tout le tour (outils et compaction), puis est retirée de l'historique ; le journal ne conserve que ses libellés, jamais le Base64.
- **`bash` sans shell** — les commandes sont exécutées en `argv` (aucune interprétation shell,
  donc pas d'injection), avec capture des sorties tronquée à 32 Ko et timeout configurable.
- **Journal de session** — chaque événement (prompts, demandes d'outils, approbations,
  résultats, compactions) est appendu dans `.a1code/session.jsonl` ; l'état se reconstruit
  par projection, la session reprend automatiquement au lancement suivant.
- **Compaction** — au-delà de 24 000 caractères de contexte, le modèle résume
  l'historique accumulé (repli troncature en cas d'échec) et l'événement est journalisé ;
  le transcript complet est conservé.
- **Mémoire inter-tours** — l'historique (questions, réponses et résultats d'outils)
  est reprojeté dans le contexte envoyé au modèle d'un prompt à l'autre.
- **Commandes de session (TUI)** — `/new`, `/model`, `/rewind <seq> [--files]`, `/undo` (restaure les fichiers du dernier tour), `/mode`, `/diff`, `/compact [focus]`, `/init`, `/effort [niveau]` (sans argument : menu des efforts supportés par le modèle, `défaut` pour le réglage OpenRouter), `/web [on|off]` (outils web OpenRouter, moteur Exa), `/image <chemin>` / `/image remove <n>`, `/paste-image` (`Alt+V`), `/queue [pop]` (la suite de la file repart hors tour), `/trust`, `/usage`, `/tools`, `/details` (déplier/replier les groupes d'outils, comme `Ctrl+O`), `/copy` (dernière réponse via OSC 52), `/help` ; `!<commande>` exécute une commande shell directe (approbation sauf lecture seule).
- **Skills** — les `SKILL.md` de `.a1code/skills/` (projet) et
  `~/.config/a1code/skills/` (utilisateur) sont indexés dans le prompt système ;
  le modèle lit le détail à la demande via `read_file`.
- **Interface TUI plein écran** (`tui`, via `pkg/tui`) et modes non interactifs (`ask`, `chat`) :
  conversation, approbations en modale, ligne de statut, même journal de session.
  La TUI ajoute : saisie multiligne avec historique, palette de commandes (`Ctrl+P`),
  groupes d'outils compactés par défaut (`Ctrl+O` ou `/details` pour l'arbre détaillé
  et les diffs), rendu markdown propre (titres, gras/italique/barré, code en ligne,
  blocs de code encadrés `╭─ lang` / `│ ` / `╰─`, tables GFM, règles pleine largeur),
  footer avec `cache` et crédits toujours visibles, molette de défilement,
  pièces jointes images sous le composer (`Alt+V` ou `/image <chemin>`), et
  coloration des diffs et du code dans le transcript.

## Démarrage rapide

Prérequis : **WSL2 Ubuntu 24.04** (Blood n'a pas de binaire Windows publié), `clang` 16+, `lld`,
`curl` **≥ 7.82.0** (transport HTTP à l'exécution ; `--json` est requis pour fragmenter les
gros corps JSON des images) et `xz-utils` (binaire compressé auto-extractible).
Pour la suite de tests et les smokes : `python3` (serveur local éphémère du test
d'intégration `CurlClient` et des smokes TUI/proxy) et `openssl` (smoke proxy/TLS).
Presse-papiers images : sous WSL2, `powershell.exe` (Windows, intégré) convertit la
capture en PNG ; sur Linux natif, installez `wl-clipboard` (`wl-paste`, Wayland) ou
`xclip` (X11), avec `base64`/`head` (coreutils).

```sh
# Dépendances système (clients Blood + linkeur + outils de test/smoke)
sudo apt-get update && sudo apt-get install -y clang lld curl xz-utils python3 openssl

# Compilateur Blood 0.0.22 (archive vérifiée SHA-256, installée dans ~/.blood)
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh
sh install.sh --version 0.0.22
export PATH="$HOME/.blood/bin:$PATH"

# Projet
git clone https://github.com/agonn78/a1code-blood ~/a1code-blood
cd ~/a1code-blood
blood pkg lock
blood build a1code.main -o a1code --release --opt=z --lto=full
```

Ou, sans compiler, le binaire de la [dernière release](https://github.com/agonn78/a1code-blood/releases)
(Linux x86_64, auto-extractible : `sh` et `xz` requis ; décompressé au premier lancement
dans `~/.cache/a1code`) :

```sh
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.2-effort/a1code
chmod +x a1code
./a1code --version
```

Aucune configuration n'est requise pour ouvrir l'interface : lancez simplement
`a1code` (TUI si un terminal est présent, sinon l'aide) ou `a1code tui`,
puis choisissez votre modèle avec `/model <nom>` dans l'interface
(et `/key <valeur>` si votre endpoint distant exige une clé).
Pour un usage par variables d'environnement (tout endpoint compatible
`POST /v1/chat/completions` convient) :

```sh
export A1CODE_MODEL="<identifiant-du-modèle>"
export A1CODE_API_KEY="<votre-clé>"        # peut rester vide pour un serveur local sans clé
export A1CODE_API_BASE="https://…/v1"      # défaut : https://openrouter.ai/api/v1

./a1code ask "résume ce projet en trois phrases"   # tour one-shot, session reprise automatiquement
./a1code tui                                        # interface plein écran (tty requis)
```

> Travaillez dans le système de fichiers Linux (`~/…`) : le store Blood ne se construit
> pas correctement sous `/mnt/c`.

## Utilisation

| Commande | Effet |
|---|---|
| `a1code` | Sans argument : TUI si un terminal est présent, sinon l'aide |
| `a1code ask [--new] [--approve] <prompt…>` | Tour one-shot en session, réponse finale sur stdout |
| `a1code tui` | TUI plein écran (conversation, approbations en modale, statut) ; tty requis |
| `a1code chat <prompt…>` | Question unique, réponse affichée (sans outils) |
| `a1code read <fichier>` | Affiche un fichier via l'outil `read_file` |
| `a1code --help` / `--version` | Aide / version |

Variables d'environnement :

| Variable | Défaut | Rôle |
|---|---|---|
| `A1CODE_MODEL` | vide (choix via `/model` dans l'interface) | modèle OpenRouter à utiliser (ex. `openai/gpt-4o-mini`) |
| `A1CODE_API_KEY` | vide (choix via `/key` ou `/connect` dans l'interface) | clé API OpenRouter (jamais journalisée) |
| `A1CODE_API_BASE` | `https://openrouter.ai/api/v1` | base de l'API (override pour tests/miroir) |

Le modèle et la base peuvent aussi être persistés dans un fichier TOML
(`$A1CODE_CONFIG`, sinon `$XDG_CONFIG_HOME/a1code/config.toml`, sinon
`~/.config/a1code/config.toml`) : les commandes `/model` et `/base` y écrivent,
les variables d'environnement restent prioritaires. La clé API ne va jamais
dans `config.toml` : elle est stockée via `/connect` dans un fichier **séparé**
`openrouter.key` (même dossier, en clair, permissions `0600` — protégez-le),
effaçable par `/disconnect`. Le mode one-shot `chat` ne persiste rien.

Migration depuis la `0.1.1` : OpenRouter est désormais l'unique fournisseur. Les
anciennes clés `provider`/`api_kind` de `config.toml` sont ignorées et l'`api_base`
héritée de l'ancien fournisseur est abandonnée au chargement (une `api_base`
explicite sans marqueur legacy ou `A1CODE_API_BASE` reste respectée). `auth.toml`
n'est plus lu : reconnectez OpenRouter avec `/connect` (clé dans `openrouter.key`)
ou via `A1CODE_API_KEY`, puis choisissez le modèle avec `/models` ou `/model`.

Le transport HTTP est délégué à `curl` : il honore les variables d'environnement
habituelles (`http_proxy`, `https_proxy`, `all_proxy`, `no_proxy`, en minuscules ;
`CURL_CA_BUNDLE`/`SSL_CERT_FILE`/`SSL_CERT_DIR`). Un endpoint distant doit rester en
`https://` — une clé envoyée en clair y serait exposée.

## Les outils du modèle

| Outil | Effet | Approbation |
|---|---|---|
| `read_file` | Lecture bornée (2000 lignes / 64 Ko max, `offset`/`limit`) | non, sauf chemin sensible |
| `list_dir` | Liste triée d'un dossier | non |
| `grep` | Recherche fixe récursive (`include`, casse, contexte), 100 lignes max, ignore secrets/binaires | non |
| `glob` | Liste récursive par motif (`**/*.blood`, `src/*.{ts,tsx}`), 200 résultats max | non |
| `write_file` | Écriture (écrase/crée), refuse les chemins sensibles | oui (ou auto-edit/allow) |
| `edit` | Remplacement exact unique ou `replace_all`, tolère CRLF/espaces de fin | oui (ou auto-edit/allow) |
| `bash` | Commande en `argv`, timeout, sorties tronquées ; `shell:true` passe par `/bin/sh -c` et reste toujours approuvé ; sandbox `bwrap` optionnelle (`sandbox = "off"|"auto"|"strict"`) | oui, sauf allowlist lecture seule |

## Architecture

```
TUI / CLI (main)
      │
      ▼
Agent — machine à états pure : événements → contexte → appels d'outils
      │        ▲                        │
  port Model   │                        ▼
      │        └──── Policy (Allow/Ask/Deny) + Approvals (TUI/ask)
      ▼
Adapters : HttpModel (OpenRouter) → wire.Client (curl) · outils (Fs/Process) · store (journal JSONL)
```

Le cœur (`events`, `agent`, `policy`) est sans I/O : il transforme des événements en
décisions. Les effets passent par des services Blood (`needs { … }`) — `Model`,
`StreamingModel`, `Approvals`, `std.sys.Fs`, `std.sys.Process` — ce que les tests
remplacent par des doublures (`Scripted`, `MemFs`, `Env.Empty`, `StubClient`) :
**toute la boucle se prouve hors-ligne, sans réseau ni clé** (un test d'intégration
`CurlClient` parle uniquement à un serveur Python sur `127.0.0.1`).

```
src/
  main.blood           CLI + modes ask/chat + commandes de session (TUI), persistance
  tui.blood            TUI minimaliste façon typ0 (cache incrémental, coût estimé, menu unique)
  tui_input.blood      textarea, keymap, historique/scoreur de palette (pur)
  tui_style.blood      tons/spans, diffs, markdown, surlignage (pur)
  agent.blood          machine à états, outils, hooks, compaction, processus persistants MCP/LSP
  events.blood         journal événementiel + projection d'état (transcript, historique)
  model.blood          ports Model / StreamingModel / StreamingPull (+ Scripted)
  model_http.blood     HttpModel OpenRouter (Chat Completions SSE, /models, /credits, cache)
  image_input.blood    validation images (signatures, plafonds, Base64), /image et presse-papiers
  wire.blood           transport HTTP minimal : client curl GET/POST (config/corps par stdin)
  wire_tests.blood     double de test en mémoire + tests du client curl local (hors build)
  tools.blood          outils + ToolSpec + checkpoints + sandbox bwrap + MCP/LSP stdio
  policy.blood         Allow/Ask/Deny, motifs sensibles, profils, règles déclaratives
  store.blood          journal JSONL (append/append_batch/SessionLog O(K), rejeu)
  config.blood         configuration par environnement (défaut OpenRouter)
  config_file.blood    config.toml persistante (model/api_base, hooks, permissions, sandbox, MCP/LSP)
  toml_mini.blood      parseur/sérialiseur TOML minimal pur
  auth.blood           clé OpenRouter dans openrouter.key (0600 atomique)
  chat.blood           type de message du protocole
```

## Développement

```sh
blood test                 # 456 tests, aucun réseau externe requis (services doublés ; serveur local python3)
blood check                # types, ownership, effets
blood lint                 # gate bloquant (warnings) ; les advice restent affichés
blood build a1code.main -o a1code --release --opt=z --lto=full
```

La CI (GitHub Actions, Ubuntu + Clang/lld + Blood 0.0.22 épinglé) exécute
`pkg lock`, les tests, le check, le lint (bloquant sur les warnings) et un
build+smoke à chaque push et pull request. Un seul build Blood produit le binaire
brut (smokes) et le packé (plafond de taille et `--version`) via
`tools/build-slim.sh --pack --raw-out`.

Performances mesurées en local (build `--release`) : tour agent scripté ≈ 6 µs et
~17 allocations ; `store.append` incrémental ≈ 200× plus rapide sur FS réel que la
réécriture complète initiale. Dans la TUI réelle, la latence reste dominée par le réseau.

## État et limites connues

**Fait** : boucle agent streaming avec annulation rapide (< 100 ms), 16 outils sous
permissions (dont glob/grep récursif, MCP/LSP persistants, jobs détachés), journal
persistant avec reprise et checkpoints, compaction structurée sur tokens réels,
mémoire inter-tours complète, TUI façon `typ0` (outils compactés, markdown rendu,
footer cache/crédits permanent, cache incrémental, coût estimé, historique du composer),
OpenRouter unique en Chat Completions (`HttpModel`, catalogue `/models`, crédits en
direct), prompt caching actif, règles de permissions `[[permissions]]` + profils,
sandbox `bwrap` optionnelle, `/rewind --files` + `/undo`, CI verte et release binaire à
chaque tag `v*`.

**Limites assumées** :

- la compaction résume par un appel modèle supplémentaire (consommé dans le budget de tours) ;
- la sandbox `bwrap` coupe le réseau et rend le système en lecture seule mais ne masque
  pas encore les secrets utilisateur dans `$HOME` ;
- le transcript projeté reste entièrement en mémoire (le rendu TUI est incrémental) ;
- l'agent reste pré-alpha : Blood 0.0.22, le binaire `curl` système et `xz-utils` ne sont pas audités ;

## Licence

Apache-2.0 — voir [LICENSE](LICENSE).
