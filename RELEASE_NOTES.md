## a1code v0.1.1 (pre-alpha)

> **Pré-alpha** : Blood est en pré-alpha (`0.0.22`, sans compatibilité descendante avant `1.0`). Ne pas utiliser en production ; gardez vos endpoints distants en `https://`.

### Nouveautés principales

- **Outils** : `glob` et `grep` récursif, `edit` avec `replace_all` et tolérance CRLF/espaces de fin, lectures exécutées en parallèle.
- **Modèles** : adaptateur Anthropic Messages natif, `models.toml`, prompt caching, compaction structurée (`/compact`).
- **Sessions & TUI** : MCP/LSP persistants, annulation rapide, coût estimé, commandes `/diff`, `/init`, `/effort`, `/mode`, `/trust`, `/undo`.
- **Sécurité** : règles `[[permissions]]` et profils, approbation des dépôts par `/trust`, sandbox `bwrap` optionnelle, `/rewind --files`.
- **Correctifs** : arrêt et rappel anti-boucle sûrs sur les lots d'outils, `config.toml` invalide jamais écrasé ; la décision d'un hook qui ne lit pas son entrée n'est plus perdue (un `deny` pouvait être ignoré, ou le processus tué par SIGPIPE).

### Installation

Binaire Linux x86_64 auto-extractible, compressé au maximum (`sh` et `xz` requis, décompressé au premier lancement dans `~/.cache/a1code`) :

```sh
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.1/a1code
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.1/SHA256SUMS.txt
sha256sum -c --ignore-missing SHA256SUMS.txt
chmod +x a1code
./a1code --version
```

Sans `xz` ou sans cache inscriptible : prendre `a1code-v0.1.1-linux-x86_64-unpacked.tar.gz`.

### Détails complets

Voir [CHANGELOG.md](https://github.com/agonn78/a1code-blood/blob/v0.1.1/CHANGELOG.md).
