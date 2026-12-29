## a1code v0.1.3-patch1

> **Important** : Blood 0.0.22 évolue vite (`0.x`, sans compatibilité descendante avant `1.0`). Ne pas utiliser en production ; gardez vos endpoints distants en `https://`.

### Nouveautés de cette version

- **Saut de ligne `Shift+Enter`** ([PR #4](https://github.com/agonn78/a1code-blood/pull/4)) — `Shift+Enter`, `Alt+Enter`, `Ctrl+J` et LF brut insèrent une nouvelle ligne dans le composer (y compris pendant un tour, sans mise en file), avec normalisation fiable du LF émis par le terminal et fermeture propre du menu slash automatique.
- **Suppression interactive des images collées** ([PR #5](https://github.com/agonn78/a1code-blood/pull/5)) — sélection d'une pièce au clavier (`↓` en dernière ligne hors historique, `←`/`→`, `Suppr`/`Backspace`/`x`, `↑`/`Échap` pour revenir à la saisie sans annuler le tour), clic souris gauche sur `×` (coordonnées SGR 0-based alignées sur le padding UI), et commandes `/image rm <n>`, `/image clear`, `/image remove all`. Format `[Image N · TYPE · TAILLE]` préservé.

### Inclus dans la lignée 0.1.3

Rappel des nouveautés de `v0.1.3` : images/presse-papiers (`/image`, `Alt+V`, `/paste-image`), `/web [on|off]` (server tools OpenRouter Exa), cartes de diff et coloration syntaxique, sous-agents multi-modèles, grants « toujours » par portée et padding global.

### Installation

Binaire Linux x86_64 auto-extractible, compressé au maximum (`sh` et `xz` requis, décompressé au premier lancement dans `~/.cache/a1code`) :

```sh
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.3-patch1/a1code
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.3-patch1/SHA256SUMS.txt
sha256sum -c --ignore-missing SHA256SUMS.txt
chmod +x a1code
./a1code --version
```

Sans `xz` ou sans cache inscriptible : prendre `a1code-v0.1.3-patch1-linux-x86_64-unpacked.tar.gz`.

### Détails complets

Voir [CHANGELOG.md](https://github.com/agonn78/a1code-blood/blob/v0.1.3-patch1/CHANGELOG.md).
