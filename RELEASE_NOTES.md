## a1code v0.1.3

> **Important** : Blood 0.0.22 évolue vite (`0.x`, sans compatibilité descendante avant `1.0`). Ne pas utiliser en production ; gardez vos endpoints distants en `https://`.

### Nouveautés de cette version

- **Images & presse-papiers** — `/image <chemin>` / `/image remove <n>`, collage **`Alt+V`** ou `/paste-image` (capture lue hors boucle UI par un worker dédié : `powershell.exe -STA` sous WSL2, `wl-paste`/`xclip` sous Linux), badges sous le brouillon et pièces conservées avec leur message dans la file d'attente. Formats PNG, JPEG, WebP et GIF (signature binaire), plafonds **4 images**, **4 Mio par image**, **8 Mio au total** ; capacité image liée au modèle et à la base API active (refus sans POST sur modèle texte), envoi Chat Completions multipart et journal limité aux libellés.
- **`/web [on|off]`** — active (opt-in) les server tools OpenRouter `openrouter:web_search` et `openrouter:web_fetch` (moteur Exa, 5 résultats max, 15 cumulés, 5 usages, 20 000 tokens de contenu), exécutés côté serveur et envoyés uniquement sur la base OpenRouter globale ; outils Beta facturés en plus des tokens.
- **Cartes de diff & coloration syntaxique** — cartes de modification pleine largeur (`New`/`Write`/`Edit`) avec gouttière dynamique, 8 lignes en mode compact et 60 lignes via `Ctrl+O`, palette classique contrastée (fond de diff uni séparé des spans syntaxiques). Lexeur multi-langages factorisé (`LangSpec` + `kw_in`, 17 profils `CodeLang`), coloration par langage dans les blocs markdown et mini-carte de diff dans `draw_approval`.
- **Sous-agents multi-modèles** — outils `task`, `list_models` et `subagent_cancel`, services `SubagentRunner`/`HttpSubagentRunner`, journaux persistants `.a1code/subagents/<id>.jsonl`, validation OpenRouter et coût, approbations corrélées (`approval_broker_loop`), commande `/subagents [cancel <id>]`.
- **Grants « toujours » par portée & padding global** — portée `cwd` normalisée avec durcissement C0/DEL/C1 UTF-8/BiDi, assainissement `sanitize_display` ligne par ligne dans `draw_approval`/`approval_card_rows`, remise à zéro complète des champs `pending_*`, padding global `(2, 1)` (`ui_padding`, replié sous 24×10 cellules).

### Inclus dans la lignée 0.1.2

- **OpenRouter unique** — Chat Completions sur `https://openrouter.ai/api/v1` (override `A1CODE_API_BASE` pour les tests/miroirs) ; clé dans `openrouter.key` (`0600`, atomique) ou `A1CODE_API_KEY`. Catalogue chat dynamique `/models` (filtre `img`, cache `models_cache.json`) et solde en direct (`/credits`, repli `/key`). `/effort` suit les capacités du modèle (`reasoning.effort`).
- **TUI** — accueil hero avec mini-scorpion, composer `> ` à curseur bloc, messages utilisateur en rouge, réponses en blanc pur, groupes d'outils compactés par défaut, diffs propres, markdown rendu, footer permanent `cache`/crédits, crédits lus en arrière-plan sans bloquer la boucle UI.
- **Fiabilité** — transport HTTP/TLS via `curl` (clé jamais en argument), annulation `Échap` fiable y compris avec `BLOOD_THREADS=1`, `/copy` et `!<commande>` interruptible.

### Installation

Binaire Linux x86_64 auto-extractible, compressé au maximum (`sh` et `xz` requis, décompressé au premier lancement dans `~/.cache/a1code`) :

```sh
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.3/a1code
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.3/SHA256SUMS.txt
sha256sum -c --ignore-missing SHA256SUMS.txt
chmod +x a1code
./a1code --version
```

Sans `xz` ou sans cache inscriptible : prendre `a1code-v0.1.3-linux-x86_64-unpacked.tar.gz`.

### Détails complets

Voir [CHANGELOG.md](https://github.com/agonn78/a1code-blood/blob/v0.1.3/CHANGELOG.md).
