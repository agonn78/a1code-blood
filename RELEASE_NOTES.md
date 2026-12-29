## a1code v0.1.4

> **Important** : Blood 0.0.22 évolue vite (`0.x`, sans compatibilité descendante avant `1.0`). Ne pas utiliser en production ; gardez vos endpoints distants en `https://`.

### Nouveautés de cette version

- **A1 Runtime & Code Mode opt-in** ([PR #14](https://github.com/agonn78/a1code-blood/pull/14)) — moteur runtime/JS pur Blood (Lots 0–8), `code_mode` opt-in (`config.toml` / `ask --code-mode`) exposant `search` + `execute` via le pont sécurisé `JsHost` (allowlist, budgets, `spill_note`, `SubTool*`), gain mesuré **16 095 → 6 990 octets (−9 105 o / ~−2 276 tokens, −56,6 %)**, et correctif OSC BEL/ST + `ESC \` dans `src/tui_style.blood`.
- **Notification compacte & contexte indépendant des sous-agents** ([PR #12](https://github.com/agonn78/a1code-blood/pull/12)) — fin de sous-agent affichée sur 1 ligne cliquable (`✓ <nom> · terminé en 12.4s` / `✗ <nom> · échec après 8.2s`, détails accessibles au clic ou `/subagents open <id>`, anciens journaux repliés) ; chaque sous-agent démarre désormais avec un contexte indépendant (mission seule vers l'enfant, retour uniquement vers le parent).
- **Notices temporaires auto-expirantes & séparateur utilisateur** ([PR #13](https://github.com/agonn78/a1code-blood/pull/13)) — les notices temporaires disparaissent automatiquement après **2,5 s** (erreurs, avertissements et opérations en cours restent visibles), et un séparateur discret `─` sépare désormais chaque nouveau message utilisateur du précédent message de l'agent.
- **CI stable sur 16 Go RAM** — `BLOOD_THREADS=1 blood test` dans `.github/workflows/ci.yml` pour éviter l'OOM lié au parallélisme par défaut (ex. `agent.blood` 15,1 Go → 0,8 Go, `runtime_e2e_tests.blood` 11,7 Go → 0,6 Go / 5× plus rapide).

### Installation

Binaire Linux x86_64 auto-extractible, compressé au maximum (`sh` et `xz` requis, décompressé au premier lancement dans `~/.cache/a1code`) :

```sh
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.4/a1code
curl -fsSLO https://github.com/agonn78/a1code-blood/releases/download/v0.1.4/SHA256SUMS.txt
sha256sum -c --ignore-missing SHA256SUMS.txt
chmod +x a1code
./a1code --version
```

Sans `xz` ou sans cache inscriptible : prendre `a1code-v0.1.4-linux-x86_64-unpacked.tar.gz`.

### Détails complets

Voir [CHANGELOG.md](https://github.com/agonn78/a1code-blood/blob/v0.1.4/CHANGELOG.md).
