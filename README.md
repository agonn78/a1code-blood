<div align="center">

<!-- Logo épinglé au commit qui l'a introduit (URL absolue : contourne le cache d'images de GitHub). À mettre à jour à chaque nouveau logo. -->
<img src="https://raw.githubusercontent.com/agonn78/a1code-blood/5fecfa886b76eb1ddb56ec80e96b84d7b0bbb234/assets/logo.png" alt="a1code" width="460">

# a1code

**Un harness d'agent de code en [Blood](https://github.com/anomalyco/blood), conçu from scratch.**

Boucle agent en streaming, outils fichiers/shell sous permissions, journal de session événementiel —
un seul binaire, zéro dépendance runtime autre que le compilateur Blood.

[![CI](https://github.com/agonn78/a1code-blood/actions/workflows/ci.yml/badge.svg)](https://github.com/agonn78/a1code-blood/actions/workflows/ci.yml)
![Blood](https://img.shields.io/badge/Blood-0.0.22-8b0000)
![License](https://img.shields.io/badge/License-Apache--2.0-blue)

</div>

> ⚠️ Blood est en pré-alpha (0.x, sans compatibilité descendante avant 1.0) et son TLS
> (`pkg/http`) est **non audité**. `a1code` est un outil de développement personnel :
> ne l'utilisez pas en production, et ne transmettez une clé API qu'à un endpoint en `https://`.

## Fonctionnalités

- **Boucle agent** — machine à états bornée (25 tours max par prompt) : le modèle peut
  enchaîner des appels d'outils, approuvés un à un, jusqu'à sa réponse finale.
- **Streaming SSE** — les réponses du modèle arrivent en deltas ; les `tool_calls` sont
  assemblés par index. Les phases de raisonnement sont signalées (« Thinking… »)
  sans jamais en montrer le contenu. Le port `Model` est interchangeable (local ou distant).
- **6 outils** — `read_file`, `write_file`, `edit`, `list_dir`, `grep`, `bash` (voir le tableau ci-dessous).
- **Permissions** — une politique centrale (`Allow`/`Ask`/`Deny`) décide avant chaque effet :
  les chemins sensibles (`.env`, clés privées, credentials…) ne s'écrivent jamais, ne se lisent
  qu'après confirmation ; toute écriture ou commande est approuvée dans la console, sauf les
  commandes `bash` en lecture seule de l'allowlist (`ls`, `cat`, `git status`…).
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
- **Commandes de session (REPL)** — `/new` (archive + nouvelle session), `/model`,
  `/rewind <seq>`, `/usage`, `/tools`, `/help`.
- **Skills** — les `SKILL.md` de `.a1code/skills/` (projet) et
  `~/.config/a1code/skills/` (utilisateur) sont indexés dans le prompt système ;
  le modèle lit le détail à la demande via `read_file`.
- **Deux interfaces** — REPL texte (`run`) et TUI plein écran (`tui`, via `pkg/tui`) :
  conversation, approbations en modale, ligne de statut, même journal de session.
  La TUI ajoute : saisie multiligne avec historique, palette de commandes (`Ctrl+P`),
  molette de défilement, et coloration des diffs et du code dans le transcript.

## Démarrage rapide

Prérequis : **WSL2 Ubuntu 24.04** (Blood n'a pas de binaire Windows publié), `clang` 16+ et `lld`.

```sh
# Dépendances système (clients Blood + linkeur)
sudo apt-get update && sudo apt-get install -y clang lld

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

Aucune configuration n'est requise pour ouvrir l'interface : lancez simplement
`a1code` (TUI si un terminal est présent, sinon l'aide) ou `a1code tui` / `a1code run`,
puis choisissez votre modèle avec `/model <nom>` dans l'interface
(et `/key <valeur>` si votre endpoint distant exige une clé).
Pour un usage par variables d'environnement (tout endpoint compatible
`POST /v1/chat/completions` convient) :

```sh
export A1CODE_MODEL="<identifiant-du-modèle>"
export A1CODE_API_KEY="<votre-clé>"        # peut rester vide pour un serveur local sans clé
export A1CODE_API_BASE="https://…/v1"      # défaut : http://localhost:11434/v1

./a1code chat "résume ce projet en trois phrases"
./a1code run                               # REPL interactive, session reprise automatiquement
./a1code tui                                 # même session, en plein écran (tty requis)
```

> Travaillez dans le système de fichiers Linux (`~/…`) : le store Blood ne se construit
> pas correctement sous `/mnt/c`.

## Utilisation

| Commande | Effet |
|---|---|
| `a1code` | Sans argument : TUI si un terminal est présent, sinon l'aide |
| `a1code run` | REPL interactive (historique + approbations console) ; `/help`, `/exit` dans la REPL |
| `a1code tui` | TUI plein écran (conversation, approbations en modale, statut) ; tty requis |
| `a1code chat <prompt…>` | Question unique, réponse affichée (sans outils) |
| `a1code read <fichier>` | Affiche un fichier via l'outil `read_file` |
| `a1code --help` / `--version` | Aide / version |

Variables d'environnement :

| Variable | Défaut | Rôle |
|---|---|---|
| `A1CODE_MODEL` | vide (choix via `/model` dans l'interface) | modèle à utiliser ; aucun défaut lié à un fournisseur |
| `A1CODE_API_KEY` | vide (choix via `/key` ou `/connect` dans l'interface) | clé du fournisseur (jamais journalisée) |
| `A1CODE_API_BASE` | `http://localhost:11434/v1` | base de l'API (serveur local par défaut) |

Le modèle et la base peuvent aussi être persistés dans un fichier TOML
(`$A1CODE_CONFIG`, sinon `$XDG_CONFIG_HOME/a1code/config.toml`, sinon
`~/.config/a1code/config.toml`) : les commandes `/model` et `/base` y écrivent,
les variables d'environnement restent prioritaires. La clé API, elle, ne va
dans `config.toml` que via `/connect` : elle est alors stockée dans un fichier
**séparé** `auth.toml` (même dossier, en clair — protégez-le), effaçable par
`/disconnect`. Le mode one-shot `chat` ne persiste rien.

Le client HTTP est configuré pour servir d'abord les endpoints locaux de développement :
les garde-fous « HTTP clair » et « adresses privées » sont relâchés pour la session.
Un endpoint distant doit rester en `https://` — une clé envoyée en clair y serait exposée.

## Les outils du modèle

| Outil | Effet | Approbation |
|---|---|---|
| `read_file` | Lecture bornée (2000 lignes / 64 Ko max) | non, sauf chemin sensible |
| `list_dir` | Liste triée d'un dossier | non |
| `grep` | Recherche de sous-chaîne fixe, 100 lignes max | non |
| `write_file` | Écriture (écrase/crée), refuse les chemins sensibles | oui |
| `edit` | Remplacement d'une occurrence exacte unique | oui |
| `bash` | Commande en `argv`, timeout, sorties tronquées | oui, sauf allowlist lecture seule |

## Architecture

```
REPL / CLI (main)
      │
      ▼
Agent — machine à états pure : événements → contexte → appels d'outils
      │        ▲                        │
  port Model   │                        ▼
      │        └──── Policy (Allow/Ask/Deny) + Approvals (console)
      ▼
Adapters : HttpModel (SSE) · outils (Fs/Process) · store (journal JSONL)
```

Le cœur (`events`, `agent`, `policy`) est sans I/O : il transforme des événements en
décisions. Les effets passent par des services Blood (`needs { … }`) — `Model`,
`StreamingModel`, `Approvals`, `std.sys.Fs`, `std.sys.Process` — ce que les tests
remplacent par des doublures (`Scripted`, `MemFs`, `Env.Empty`, Stub HTTP) :
**toute la boucle se prouve hors-ligne, sans réseau ni clé.**

```
src/
  main.blood       CLI + REPL (approbations console, reprise de session)
  tui.blood        TUI plein écran (pkg/tui) : conversation, modale d'approbation, statut
  agent.blood      machine à états, dispatch des outils, compaction
  events.blood     journal événementiel + projection d'état (transcript, historique)
  model.blood      ports Model / StreamingModel (+ doublure Scripted)
  model_http.blood adapter SSE réel (tool-calls assemblés par index)
  tools.blood      les 6 outils + descripteurs ToolSpec
  policy.blood     Allow / Ask / Deny, motifs sensibles
  store.blood      journal JSONL (append incrémental, rejeu, préfixe)
  config.blood     configuration par environnement, agnostique du fournisseur
  chat.blood       type de message du protocole Chat Completions
```

## Développement

```sh
blood test                 # 324 tests, aucun réseau requis (services doublés)
blood check                # types, ownership, effets
blood lint                 # gate bloquant (warnings) ; les advice restent affichés
blood build a1code.main -o a1code --release --opt=z --lto=full
```

La CI (GitHub Actions, Ubuntu + Clang/lld + Blood 0.0.22 épinglé) exécute
`pkg lock`, les tests, le check, le lint (bloquant sur les warnings) et un
build+smoke à chaque push et pull request.

Performances mesurées en local (build `--release`) : tour agent scripté ≈ 6 µs et
~17 allocations ; `store.append` incrémental ≈ 200× plus rapide sur FS réel que la
réécriture complète initiale. En REPL réelle, la latence reste dominée par le réseau.

## État et limites connues

**Fait** : boucle agent streaming, 6 outils sous permissions, journal persistant avec
reprise, compaction par résumé modèle, mémoire inter-tours complète (outils inclus),
REPL + TUI avec parité des commandes de session, configuration persistante,
`/connect` et `/models` (fournisseurs OpenCode Zen et Ollama local), CI verte
et release binaire à chaque tag `v*`.

**Limites assumées** :

- pas d'affichage token-par-token en direct (les deltas sont journalisés et affichés
  coalescés à la fin du tour) ;
- la compaction résume par un appel modèle supplémentaire (consommé dans le budget de tours) ;
- les sous-processus `bash` héritent de l'environnement du parent (la clé API n'est pas
  filtrée de leur env) — évitez de lancer des commandes non approuvées ;
- le transcript projeté reste entièrement en mémoire sur les très longues sessions ;
- les résultats d'outils sont rejoués entre tours sans le message assistant `tool_calls` d'origine (choix v1) ;
- pas d'annulation d'un tour en cours (la sortie se fait entre deux tours) ;

## Licence

Apache-2.0 — voir [LICENSE](LICENSE).
