## a1code v0.1.3-patch2

> **Important** : Blood 0.0.22 évolue vite (`0.x`, sans compatibilité descendante avant `1.0`). Ne pas utiliser en production ; gardez vos endpoints distants en `https://`.

### Nouveautés de cette version

- **Approbation « Toujours » = wildcard de session `*`** ([PR #6](https://github.com/agonn78/a1code-blood/pull/6)) — le choix `2`/`a` autorise la session entière sans re-prompter, hors écritures sensibles (`.env`, `.ssh`, `.key`, `.pem`…) qui restent bloquées en amont par la policy.
- **Suivi live et vue session des sous-agents** ([PR #7](https://github.com/agonn78/a1code-blood/pull/7)) — suivi en direct (démarrage, appels d'outils, deltas, statut), menu interactif `/subagents` sans argument, vue session en lecture seule (`/subagents open <id>`) et annulation (`/subagents cancel <id>`).
- **HTTP 429 OpenRouter : `X-Should-Retry` et `X-RateLimit-*`** ([PR #8](https://github.com/agonn78/a1code-blood/pull/8)) — arrêt immédiat si `X-Should-Retry: false`, lecture et résumé des en-têtes `X-RateLimit-*` (jamais la clé API), `Retry-After` honoré jusqu'à 60 s, `X-RateLimit-Reset` au-delà arrête avec un détail explicite, backoff sinon.
- **Cohérence texte et streaming** ([PR #9](https://github.com/agonn78/a1code-blood/pull/9)) — séparateur streaming `"\n\n"` entre itérations, `USAGE` complet et cohérent (toutes les commandes de session, `/thinking` inclus), messages FR/EN et formatage centralisé dans `prompt.blood`.
- **Thinking en temps réel gris discret** ([PR #10](https://github.com/agonn78/a1code-blood/pull/10)) — `/thinking [on|off]` (opt-in `show_thinking = true`) affiche le raisonnement en direct en gris discret avec `Thought for X.Y sec` en fin de raisonnement, assaini et borné, jamais journalisé.
- **Syntax highlighting éditorial** ([PR #11](https://github.com/agonn78/a1code-blood/pull/11)) — lexeur stateful, `CodeLang.Diff`, largeurs de cellules terminal (CJK/emoji), palette canonique WCAG (`quiet` `#8A8A8A`, `faint` `#7D7D7D`) et coloration des blocs de code/diffs.

### Inclus dans la lignée 0.1.3

Rappel des nouveautés de `v0.1.3` : images/presse-papiers (`/image`, `Alt+V`, `/paste-image`), `/web [on|off]` (server tools OpenRouter Exa), cartes de diff et coloration syntaxique, sous-agents multi-modèles, grants « toujours » par portée et padding global ; et de `v0.1.3-patch1` : saut de ligne `Shift+Enter`/`Alt+Enter`/`Ctrl+J`/LF et suppression interactive des images collées (clavier/souris, `/image rm|clear|remove all`).

### Installation

Binaire Linux x86_64 auto-extractible, compressé au maximum (`sh` et `xz` requis, décompressé au premier lancement dans `~/.cache/a1code`) :

```sh
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.3-patch2/a1code
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.3-patch2/SHA256SUMS.txt
sha256sum -c --ignore-missing SHA256SUMS.txt
chmod +x a1code
./a1code --version
```

Sans `xz` ou sans cache inscriptible : prendre `a1code-v0.1.3-patch2-linux-x86_64-unpacked.tar.gz`.

### Détails complets

Voir [CHANGELOG.md](https://github.com/agonn78/a1code-blood/blob/v0.1.3-patch2/CHANGELOG.md).
