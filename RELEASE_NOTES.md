## a1code v0.1.2-effort

> **Important** : Blood 0.0.22 évolue vite (`0.x`, sans compatibilité descendante avant `1.0`). Ne pas utiliser en production ; gardez vos endpoints distants en `https://`.

### Nouveautés de cette version

- **`/effort` piloté par le modèle** — sans argument, `/effort` ouvre un menu avec les efforts réellement supportés par le modèle courant (`reasoning.supported_efforts` du catalogue OpenRouter, dans l'ordre exposé), par exemple `high`, `medium`, `low`, `minimal` pour `google/gemini-3.5-flash`, plus une entrée `défaut` qui restaure le réglage OpenRouter (`medium` ici). Navigation `↑↓`, filtrage en tapant, Entrée pour choisir, Échap pour fermer.
- **Validation directe** — `/effort <niveau>` reste utilisable (`/effort minimal`, `/effort xhigh`, `/effort off`) et refuse les niveaux non supportés par le modèle. `none` n'est proposé et accepté que s'il est supporté et que le raisonnement n'est pas `mandatory` ; `supported_efforts: null` propose tous les niveaux de la passerelle ; un champ absent affiche `effort non exposé par ce modèle`.
- **Envoi Chat Completions** — quand un effort explicite est choisi, les requêtes envoient `reasoning: {effort: ...}` ; en mode `défaut`, le champ est omis pour laisser OpenRouter décider. Un changement de modèle remet l'effort au défaut.
- **Catalogue et cache** — les métadonnées `reasoning` (`supported_efforts`, `default_effort`, `default_enabled`, `mandatory`) sont conservées dans `models_cache.json` ; un ancien cache reste lisible et `/effort` invite alors à lancer `/models refresh`, qui recharge la fiche du modèle courant et réinitialise un effort devenu non supporté.

### Inclus dans la lignée 0.1.2

- **OpenRouter unique** — Chat Completions sur `https://openrouter.ai/api/v1` (override `A1CODE_API_BASE` pour les tests/miroirs) ; clé dans `openrouter.key` (`0600`, atomique) ou `A1CODE_API_KEY`. Catalogue chat dynamique `/models` (filtre `img`, cache `models_cache.json`) et solde en direct (`/credits`, repli `/key`).
- **TUI** — accueil hero avec mini-scorpion, composer `> ` à curseur bloc, messages utilisateur en rouge, réponses en blanc pur, groupes d'outils compactés par défaut, diffs propres, markdown rendu, footer permanent `cache`/crédits, crédits lus en arrière-plan sans bloquer la boucle UI.
- **Fiabilité** — transport HTTP/TLS via `curl` (clé jamais en argument), annulation `Échap` fiable y compris avec `BLOOD_THREADS=1`, `/copy` et `!<commande>` interruptible.

### Installation

Binaire Linux x86_64 auto-extractible, compressé au maximum (`sh` et `xz` requis, décompressé au premier lancement dans `~/.cache/a1code`) :

```sh
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.2-effort/a1code
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.2-effort/SHA256SUMS.txt
sha256sum -c --ignore-missing SHA256SUMS.txt
chmod +x a1code
./a1code --version
```

Sans `xz` ou sans cache inscriptible : prendre `a1code-v0.1.2-effort-linux-x86_64-unpacked.tar.gz`.

### Détails complets

Voir [CHANGELOG.md](https://github.com/agonn78/a1code-blood/blob/v0.1.2-effort/CHANGELOG.md).
