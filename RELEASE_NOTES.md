## a1code v0.1.2 (pre-alpha)

> **Pré-alpha** : Blood est en pré-alpha (`0.0.22`, sans compatibilité descendante avant `1.0`). Ne pas utiliser en production ; gardez vos endpoints distants en `https://`.

### Nouveautés principales

- **OpenRouter unique** — Chat Completions sur `https://openrouter.ai/api/v1` (override `A1CODE_API_BASE` conservé pour les tests/miroirs) ; clé dans `openrouter.key` (`0600`, atomique) ou `A1CODE_API_KEY`. Catalogue chat dynamique `/models` (filtre `img`, cache `models_cache.json`) et solde en direct (`/credits`, repli `/key`, libellés `crédits $X` / `clé $X`).
- **TUI plus proche de Claude Code / Antigravity** — accueil hero avec mini-scorpion, composer `> ` à curseur bloc, messages utilisateur en rouge (`> ` gras `#D70000`, texte `#FF5F5F`), réponses en blanc pur, footer avec branche git. Les appels d'outils sont compactés par défaut (`● résumé (+N/−M) ✓ · ctrl+o`), erreurs toujours visibles, dépliés en arbre `├ / └` avec diffs propres pleine largeur.
- **Markdown rendu** — titres H1/H2/H3 colorés, gras/italique/barré, code en ligne sur pastille, liens `texte (url)`, blocs de code encadrés `╭─ lang` / `│ ` / `╰─` (fences `` ``` `` et `~~~` avec longueur d'ouverture respectée), tables GFM, règles et citations.
- **Footer permanent** — à gauche `dossier (branche) · plan · notice`, à droite `cache XX% · ctx YY% · coût · crédits $Z` ; `cache` et crédits ne disparaissent jamais (placeholders `cache —` / `crédits —`), mesure en cellules terminal (CJK), troncature progressive.
- **Fiabilité** — crédits OpenRouter lus en arrière-plan sans jamais bloquer la boucle UI ; sonde périodique annulée en fin de tour et à la sortie, y compris avec `BLOOD_THREADS=1` ; transport HTTP/TLS via `curl` (clé jamais en argument), annulation `Échap` fiable, `/copy` et `!<commande>` interruptible.

### Migration depuis la 0.1.1

OpenRouter devient l'unique fournisseur : les fournisseurs multiples, `auth.toml` et l'adaptateur Anthropic natif sont retirés. Au chargement, les clés legacy `provider`/`api_kind` sont ignorées et l'`api_base` héritée de l'ancien fournisseur est abandonnée — une clé OpenRouter ne peut plus partir vers l'ancien endpoint. Le modèle enregistré est conservé ; une `api_base` explicite sans marqueur legacy ou `A1CODE_API_BASE` reste respectée.

Reconnectez OpenRouter avec `/connect` (la clé est écrite dans `openrouter.key`), `/key` ou `A1CODE_API_KEY`, puis choisissez le modèle avec `/models` ou `/model`.

### Installation

Binaire Linux x86_64 auto-extractible, compressé au maximum (`sh` et `xz` requis, décompressé au premier lancement dans `~/.cache/a1code`) :

```sh
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.2/a1code
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.2/SHA256SUMS.txt
sha256sum -c --ignore-missing SHA256SUMS.txt
chmod +x a1code
./a1code --version
```

Sans `xz` ou sans cache inscriptible : prendre `a1code-v0.1.2-linux-x86_64-unpacked.tar.gz`.

### Détails complets

Voir [CHANGELOG.md](https://github.com/agonn78/a1code-blood/blob/v0.1.2/CHANGELOG.md).
