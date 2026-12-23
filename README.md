# ewancode-blood

Harness d'agent de code en [Blood](https://github.com/anomalyco/blood), conçu from scratch :
un seul binaire, boucle agent, outils fichiers/shell sous permissions, REPL.
Le modèle est un port interchangeable : tout fournisseur compatible
`POST /v1/chat/completions` convient, aucun n'est présupposé par le code.

> État : **phase 0** — squelette vérifiable. `ewancode chat "<prompt>"` appelle
> l'endpoint configuré (réponse bufferisée) ; `ewancode read <fichier>`
> démontre l'outil `read_file`. Boucle agent/tool-calling ensuite.

⚠️ Blood est en pré-alpha (0.x, aucun back-compat avant 1.0) et son TLS (`pkg/http`)
est **non audité** : usage de développement personnel uniquement, pas de production.

## Développement (WSL2 Ubuntu)

Blood n'a pas de binaire Windows publié : tout se fait sous WSL2 (Clang 16+, `ld.lld` requis),
et le store Blood doit vivre dans le système de fichiers Linux — pas sous `/mnt/c`.

```sh
wsl -d Ubuntu-24.04
export PATH="$HOME/.blood/bin:$PATH"     # blood 0.0.19
git clone https://github.com/agonn78/ewancode-blood ~/ewancode-blood
cd ~/ewancode-blood
blood test                               # tests Stub/MemFs : aucun réseau, aucune clé requise
blood check && blood lint                # gate de fin
blood build ewancode.main -o ewancode
./ewancode --help
EWANCODE_MODEL=<ton-modèle> EWANCODE_API_KEY=… ./ewancode chat "résume ce projet"
```

Configuration (phase 0, variables d'environnement) :

| Variable | Défaut | Rôle |
|---|---|---|
| `EWANCODE_API_KEY` | — (obligatoire pour `chat` distant) | clé du fournisseur configuré |
| `EWANCODE_MODEL` | — (obligatoire) | modèle à utiliser, aucun défaut présupposé |
| `EWANCODE_API_BASE` | `http://localhost:11434/v1` | base de l'API (serveur local par défaut) |

La clé API ne doit jamais être écrite dans le repo ni dans les logs.
