## a1code v0.1.3-patch3

> **Important** : Blood 0.0.22 évolue vite (`0.x`, sans compatibilité descendante avant `1.0`). Ne pas utiliser en production ; gardez vos endpoints distants en `https://`.

### Nouveautés de cette version

- **Prompt de compaction structuré en 8 sections** (`d56bc0d`) — consignes/interdictions de l'utilisateur citées mot pour mot, fait / reste à faire, décisions et raisons, erreurs exactes, environnement et commandes recopiés à l'identique, mise à jour d'un résumé précédent, anti-hallucination (« n'invente rien ; signale ce qui n'est pas vérifié »), « aucun » pour une section vide, ni contenu de fichiers ni longues sorties, aucun secret (clé/jeton/mot de passe uniquement localisé), aucun appel d'outil.
- **Correction du bug de troncature (`4. F`) & suppression de la limite de tokens** — retrait de `truncate_chars(text, 2000)` et de l'objectif `1 500 tokens` : le résumé de compaction est conservé intégralement, avec un objectif de concision sans troncature ; `tokens_in`/`tokens_out` capturés depuis `PullChunk.Usage` sur `Event.ContextCompacted`, rétrocompatibles avec les anciens `session.jsonl`.
- **Bloc de compaction repliable & dividers HR** — section séparée `▸ Compacté (xxx tokens IN / xx tokens out)` repliée par défaut, dépliable/repliable au clic (Markdown complet dans son propre bloc), et séparateurs horizontaux discrets (`─`) pour aérer la compaction et les groupes d'actions (`edit`, `write_file`, lectures, `bash`, `task`).
- **Sous-agents à tours illimités** — `subagent_max_turns = 0` par défaut, y compris `explore`, sans clamp `1..=50` ; protégés par l'anti-boucle, `CancelToken`/Échap et l'auto-compaction, façon Claude Code / OpenCode.
- **Sous-agents multi-lignes cliquables** — 1 ligne par sous-agent, plafond relevé à 8 + `(+N autres)` cliquable, visibles même en tâche de fond, clic ouvre la vue session lecture seule, boutons `[← Retour]` / `[Annuler]` cliquables.
- **TUI mouse-friendly partout** (raccourcis clavier conservés) — compaction, groupes d'outils, sous-agents, choix d'approbation (`1/2/3`), options `ask_user_question`, items de menus (clic dehors = fermer), aide `/help`, pilules du footer (`/models`, `/effort`, `/thinking`, `/web`, `/subagents`, `/queue`, `/help`) et pièces jointes existantes.

### Inclus dans la lignée 0.1.3

Rappel des nouveautés de `v0.1.3` : images/presse-papiers (`/image`, `Alt+V`, `/paste-image`), `/web [on|off]` (server tools OpenRouter Exa), cartes de diff et coloration syntaxique, sous-agents multi-modèles, grants « toujours » par portée et padding global ; de `v0.1.3-patch1` : saut de ligne `Shift+Enter`/`Alt+Enter`/`Ctrl+J`/LF et suppression interactive des images collées (clavier/souris, `/image rm|clear|remove all`) ; et de `v0.1.3-patch2` : « Toujours » = wildcard de session `*`, suivi live et vue session des sous-agents, `X-Should-Retry`/`X-RateLimit-*` sur HTTP 429 OpenRouter, cohérence texte/streaming, thinking en temps réel gris discret et syntax highlighting éditorial.

### Installation

Binaire Linux x86_64 auto-extractible, compressé au maximum (`sh` et `xz` requis, décompressé au premier lancement dans `~/.cache/a1code`) :

```sh
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.3-patch3/a1code
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.3-patch3/SHA256SUMS.txt
sha256sum -c --ignore-missing SHA256SUMS.txt
chmod +x a1code
./a1code --version
```

Sans `xz` ou sans cache inscriptible : prendre `a1code-v0.1.3-patch3-linux-x86_64-unpacked.tar.gz`.

### Détails complets

Voir [CHANGELOG.md](https://github.com/agonn78/a1code-blood/blob/v0.1.3-patch3/CHANGELOG.md).
