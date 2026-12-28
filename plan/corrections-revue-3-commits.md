# Plan de correction — revue des commits `78e4320`, `6f7ee2b`, `1dcb53a`

Référence de la revue : branche `main` au commit `1dcb53a`.
Périmètre : fiabiliser les smokes TUI/CI, nettoyer les chemins `/connect` et `/queue`,
puis compléter la couverture des outils web et de la capture presse-papiers.

Contraintes à respecter :

- Blood 0.0.22 épinglé ; pas de release ni de tag.
- `blood check`, `blood lint` (0 warning bloquant), `blood test` (sans cache) avant push.
- Binaire packé sous `SIZE_CEILING` (`922937` octets dans `.github/workflows/ci.yml`).
- Attentes des smokes pilotées par événements (pas de délai fixe), avec échéances de garde-fou.
- Ne pas copier de code de `typ0`, `grok-build` ou `mistral-vibe`.

---

## Priorité 1 — Smoke `/connect+file` : faux positif ANSI sur `b"2"`

**Fichier** : `tools/tui_smoke.py:1328-1335` (`queued_connect_pauses_queue_scenario`)

**Problème**
Le prédicat `lambda b: b"2" in b` est vrai sur n'importe quelle séquence ANSI truecolor
(`\x1b[38;2;...m`, `\x1b[48;2;...m`) ou déplacement curseur (`\x1b[2C`, etc.), avant même
que le prompt soit réellement mis en file. L'attente ne prouve donc pas le compteur
`en file (2)`.

**Correction**
1. Ajouter un helper de test qui retire les séquences CSI/OSC avant comparaison, par
   exemple :
   ```python
   ANSI_RE = re.compile(rb"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")

   def strip_ansi(data):
       return ANSI_RE.sub(b"", data)
   ```
2. Attendre le texte rendu sans ANSI : soit `b"en file (2)"` directement, soit le
   fragment réémis par le rendu différentiel (ex. `re.search(rb"en file \([^)]*2\)", strip_ansi(b))`).
   Vérifier le comportement réel en WSL pour confirmer que le rendu différentiel émet
   bien assez de caractères pour distinguer `(2)` de `(1)`.
3. Mettre à jour le commentaire des lignes 1329-1331 en conséquence.
4. En cas d'échec, conserver `t.buf[-300:]` dans le message d'assertion.

**Validation**
- Smoke complet en WSL (`python3 tools/tui_smoke.py ./dist/a1code-raw`), éventuellement
  avec `BLOOD_THREADS=1`.
- Vérifier que le scénario échoue bien si l'on retire l'attente (test de mutation rapide
  local, non commité).

---

## Priorité 1 — Smoke sortie pendant capture : restaurer la couverture du premier `Ctrl+C`

**Fichier** : `tools/tui_smoke.py:1538-1565` (`clipboard_exit_cancels_inflight_scenario`)

**Problème**
Le commit `1dcb53a` a supprimé la vérification de `"appuyez encore sur ctrl+c pour quitter"`
et l'a remplacée par `t.read(0.05)` + second `\x03` à l'aveugle. Ce scénario est le seul
test du dépôt à couvrir `ctrl_c_armed` et ce message (`src/tui.blood:4134-4135`,
`4655-4658`). De plus `Tui.read(0.05)` (`tools/tui_smoke.py:216-226`) rend la main dès le
premier octet lisible, donc le délai n'est pas garanti. La cause de l'échec CI du run
`52333249558` reste inexpliquée.

**Correction**
1. Après `t.send(b"\x1bv")` et la détection de `started_file`, vider/attendre la fin du
   rendu transitoire (ex. attendre `lecture du presse-papiers` sans ANSI, ou vider `t.buf`
   après stabilisation) avant d'envoyer le premier `\x03`.
2. Envoyer le premier `\x03`, puis attendre de façon événementielle que le texte sans ANSI
   contienne `appuyez encore` (helper `strip_ansi` partagé avec la Priorité 1).
   - Pourquoi l'ancienne vérification échouait en CI : si le rendu différentiel coupe la
     chaîne ou si un rendu `Alt+V` arrive après avoir vidé `t.buf`, l'attente peut être
     sensible au timing. Diagnostiquer avec un dump `repr(t.buf[-400:])` si le problème
     réapparaît en CI ; ne pas masquer un échec sans preuve.
3. Envoyer le second `\x03`, attendre `wait_exit(2.0)` et vérifier `returncode == 0`.
4. Ajouter `t.buf[-300:]` dans les messages d'assertion de `wait_exit` et `returncode`.
5. Documenter dans le commentaire/docstring le choix de `2.0` s (le délai de capture est
   `CLIPBOARD_TIMEOUT_NS = 4 s` dans `src/image_input.blood:20`, donc 2 s distingue bien
   une annulation active d'un timeout).
6. Optionnel : ajouter un test unitaire Blood ciblant `ctrl_c_armed` + rendu du message
   (si un point d'entrée testable existe sans terminal réel), ou au minimum un test qui
   vérifie `strip_ansi` sur une sortie ANSI truecolor.

**Validation**
- Smoke complet en WSL, plus exécution répétée du seul scénario (ou du smoke entier 3 fois)
  avec `BLOOD_THREADS=1` pour vérifier l'absence de flakiness.
- Vérifier que le faux `powershell.exe` est bien libéré/terminé à la sortie (le `finally`
  écrit `release_file` après `wait_exit`, ce qui prouve déjà que `a1code` a rendu la main ;
  on peut enregistrer le PID du sous-processus dans un fichier et vérifier qu'il n'existe
  plus après `wait_exit`).

---

## Priorité 2 — CI : annotation `::error` robuste

**Fichier** : `.github/workflows/ci.yml:75-82`

**Problème**
`head -c 900` tronque la fin du traceback (où se trouve l'`AssertionError`), peut couper
un caractère UTF-8, et les caractères `%`/`\r` ne sont pas neutralisés pour les workflow
commands GitHub Actions.

**Correction**
1. Prendre la fin du log ou la dernière ligne utile plutôt que le début :
   - par exemple extraire la dernière ligne non vide contenant `AssertionError` / `Error`
     si présente, sinon les 900 derniers octets ; ou utiliser `tail -c 900` après
     `tr -d '\r'`.
2. Neutraliser les caractères réservés des workflow commands :
   ```bash
   msg="${msg//%/%25}"
   msg="${msg//$'\n'/%0A}"
   msg="${msg//$'\r'/%0D}"
   ```
   (ou équivalent avec `sed`).
3. Tronquer sur une frontière UTF-8 valide (ex. `iconv -c -f UTF-8 -t UTF-8` ou couper via
   Python) ; a minima, éviter `head -c` au milieu d'un caractère multi-octets.
4. Vérifier que `cat smoke-tui.err` reste présent pour le log complet.

**Validation**
- Syntaxe YAML (relire / `python3 -c "import yaml; yaml.safe_load(...)"` si PyYAML dispo).
- En local : simuler un échec (`exit 1` + stderr multi-lignes avec `%`, accents, > 900
  octets) dans un shell bash et vérifier la ligne `::error ...` produite.

---

## Priorité 2 — `/connect` : supprimer le `consume_composer` redondant

**Fichier** : `src/tui.blood:3228-3254`

**Problème**
`consume_composer(mut app, consume)` est appelé ligne `3229` avant le `match`, puis une
seconde fois ligne `3247` dans `if !app.key_mode`. Le second appel est mort, et si un
chemin futur entrait en `key_mode` avec `consume = true`, la ligne `3229` effacerait le
tampon de clé avant le test `!app.key_mode`.

**Correction**
- Supprimer `consume_composer(mut app, consume)` de la ligne `3229`.
- Le déplacer dans la branche `.Some(a)` (juste après `let key_t...` ou avant la
  sauvegarde), pour que `/connect <clé>` consomme toujours le composer.
- Conserver l'unique `consume_composer` dans `if !app.key_mode` pour la branche `.None`.
- Vérifier qu'aucun autre chemin de `.Some(.Connect ...)` ne dépend de la consommation
  (ex. `/connect` différé depuis la file : `consume = false` dans `dispatch_submit`,
  donc le comportement doit rester identique).
- Ajouter/adapter un test TUI si pertinent : `/connect <clé>` depuis le composer efface
  la saisie ; `/connect` sans argument met le brouillon de côté sans le perdre.

**Validation**
- `blood test` sur `src/tui.blood`, puis suite complète.
- Smoke scénarios `/connect` différé et `connect+file`.

---

## Priorité 3 — Notice `/queue pop` hors tour et reprise après échec `/connect`

**Fichier** : `src/tui.blood:882-887`, `4068-4076`

**Points**
1. `/queue pop` hors tour : `submit` (`src/tui.blood:2994-2995`) appelle aussitôt
   `drain_queue_loop` ; si la suite est un prompt normal, `launch_prompt` fait
   `app.notice = ""` (`2825`) et la notice `"la suite repart"` n'est jamais vue.
   - Décider du comportement attendu : soit garder le comportement actuel (le message
     suivant part immédiatement, ce qui est le contrat principal) et ajuster la notice
     pour qu'elle ne promette pas une visualisation, soit laisser la notice vivante
     jusqu'au prochain rendu significatif. Le plus simple : ne pas modifier le
     démarrage automatique, mais vérifier que la notice ne masque pas un message plus
     important (ex. erreur de lancement).
   - Ajouter un test de non-régression : `/queue pop` hors tour avec un deuxième élément
     déclenche bien le POST du deuxième élément, et avec un deuxième élément bloqué
     (modèle texte + image), la notice d'erreur du blocage reste visible.
2. Reprise automatique après `/connect` vide sans clé (`key_mode_key:3867-3870`) :
   `handle_key_cancellable:4070` draine dès que `key_mode` repasse à `false`, même après
   `"erreur : clé API requise"`. C'est défendable (ne pas bloquer la file), mais à
   trancher explicitement :
   - Option A (recommandée) : conserver la reprise et le documenter dans `AGENTS.md` /
     commentaire.
   - Option B : ne reprendre que si le mode clé a été quitté avec une clé valide ou par
     Échap (distinguer `leave_key_mode` avec un booléen `resume` ou un champ d'état),
     avec test associé.
   Choisir une option et la refléter dans un test.

**Validation**
- Tests Blood ciblés + smoke TUI.

---

## Priorité 3 — Capture presse-papiers : éviter le `read_stdout_within` après EOF

**Fichier** : `src/image_input.blood:215-279`

**Problème**
Une fois `stdout_eof = true`, la boucle rappelle `child.read_stdout_within(...)` à chaque
itération avant `wait_within(25 ms)`. Il n'y a plus de busy-spin CPU, mais c'est un
syscall inutile par cycle tant que le processus vit.

**Correction**
- Encadrer la lecture par `if !stdout_eof { ... }` ou restructurer :
  - quand `stdout_eof` est vrai : appeler directement `child.wait_within(25 ms)` ;
  - sinon : lire, détecter EOF, puis attendre.
- Vérifier que `child.close()` ramasse bien `output.stdout` résiduel et que la
  revérification `out.len() + output.stdout.len() > MAX_BASE64_CHARS + 16` reste correcte.
- Mettre à jour le commentaire (lignes 251-253) si la structure change.

**Validation**
- `blood test` complet (tests `image_input` et presse-papiers).
- Smoke `clipboard_stdout_cap_scenario`, `clipboard_cancelled_requests_skip_scenario`,
  `clipboard_exit_cancels_inflight_scenario`.

---

## Priorité 3 — Outils web : couverture et information utilisateur

**Fichiers** : `src/model_http_tests.blood:28-68`, `src/model_http.blood:256-289, 2288-2305`,
`src/tui.blood:821-845, 1158-1164`

1. **Tests manquants** : ajouter des tests `HttpModel` pour `reply_streaming` et `open`
   avec `web_tools: true` (vérifier la presence de `openrouter:web_search` /
   `web_fetch` dans le corps POST de chaque chemin), sur le modèle des lignes 50-65.
2. **Reconstruction de `tools_cached`** : `chat_tools_json_for(cfg.clone())` est appelé
   dans `reply`, `reply_streaming` et `open`. Si `layer_step` le permet avec le compilateur
   actuel, mémoïser une seule fois au niveau du layer ; sinon laisser tel quel avec un
   commentaire expliquant la contrainte Blood.
3. **Notice `/web`** : rappeler dans la notice d'activation (ou l'aide `/help`) que les
   server tools sont Beta, facturés par OpenRouter en plus des tokens, et non persistés
   entre lancements (déjà dans README/CHANGELOG).
4. **Normalisation d'URL** : `web_tools_supported` est fail-closed par comparaison exacte.
   Documenter cette sensibilité à la casse (ne pas élargir sans raison) ou normaliser
   schéma/hôte en minuscules si `normalize_api_base` est étendu — dans ce cas ajouter des
   tests (`HTTPS://OPENROUTER.AI/api/v1`).
5. **Plafond CI** : garder `SIZE_CEILING: 922937` sauf si le binaire grossit au-delà de la
   marge ; re-mesurer après corrections et mettre à jour la commentaire/CHANGELOG.

---

## Ordre d'exécution suggéré

1. Priorité 1 (smokes + CI) : `tools/tui_smoke.py`, `.github/workflows/ci.yml`.
2. Priorité 2 (`src/tui.blood` `/connect`, test associé).
3. Priorité 3 (`src/image_input.blood`, notices/tests, `src/model_http_tests.blood`).
4. Mettre à jour `CHANGELOG.md` (section `[Unreleased]`) et `AGENTS.md` si des invariants
   ou comportements changent (reprise file après échec `/connect`, plafond capture).
5. Gate complète avant push :
   - `blood check`
   - `blood lint` (0 warning)
   - `blood test` sans cache
   - `tools/build-slim.sh --pack --raw-out` et mesure du binaire sous `SIZE_CEILING`
   - `python3 tools/tui_smoke.py ./dist/a1code-raw` (normal + `BLOOD_THREADS=1`)
   - `python3 tools/proxy_smoke.py` et smoke `ask` si le temps le permet
   - vérifier `--version` du binaire packé (`a1code 0.1.2-effort`)
6. Commits séparés par thème (smoke/CI, `/connect`, capture/web) puis push sur `main`.
   Aucun tag ni release.
