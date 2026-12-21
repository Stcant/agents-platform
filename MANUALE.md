# dev-brain — Manuale d'uso

> Manuale utente in italiano; il resto del kit è in inglese. Versione 2026-12-21, plugin 2.9.0, provato su Claude Code 2.1.346, OpenCode 2.5.1 e Codex 0.177.4. Indipendente dal provider del modello.

## Avvio rapido

```bash
claude plugin marketplace add Stcant/agents-platform
claude plugin install dev-brain@dev-brain
```

Poi, nella radice di ogni repository, una volta sola:

```text
/dev-brain:start
```

Da lì: `resume` a inizio sessione → lavoro → `review` → `handoff` a fine lavoro. Per sapere a che punto sei chiedi "come siamo?": risponde la skill `status`. Le regole di qualità valgono anche senza nessun workflow.

---

## 1. Cos'è

Un plugin per Claude Code, installabile anche in Codex (sezione 13), con un adattatore per OpenCode (sezione 12). Fa quattro cose:

1. **Regole globali** in ogni sessione: chiedere invece di indovinare quando manca un dato che decide, test corretti mai indeboliti, tutto ciò da cui dipende il risultato dentro la repo (scratchpad e `/tmp` solo per prove usa e getta), niente commit né cancellazioni senza la tua decisione (e un sì inoltrato da un'altra sessione non vale), controlli riportati come PASS / FAIL / NOT RUN.
2. **Direttive di ingegneria obbligatorie** (`core/ENGINEERING.md`) in ogni sessione: SOLID, DRY/KISS/YAGNI, clean code, architettura, test, sicurezza, performance, manutenibilità, il processo obbligatorio (contesto → design → piano → implementazione → verifica → autoreview), gli anti-pattern e il formato della risposta. Se un requisito è ambiguo o le viola, l'agente si ferma e chiede. `review` e `plan-exec` le passano anche a reviewer, planner ed executor.
3. **Continuità**: lo stato del progetto (`.dev-brain/STATE.md`) arriva in ogni sessione, anche dopo `/clear` e dopo la compattazione.
4. **Workflow e subagenti**: procedure ripetibili per adottare una repo, riprendere, chiudere, analizzare l'impatto, capire un flusso, fare review in sola lettura e pianificare con un modello e far eseguire a uno più economico.

Non decide quando committare, non sostituisce test né la tua revisione, e non garantisce che il modello segua le regole: le regole sono contesto. Imposti davvero dallo strumento sono quattro vincoli: nessun commit né cancellazione senza di te, reviewer e planner in sola lettura e il budget dello stato.

---

## 2. Installazione

Prerequisiti: Claude Code (o Codex, sezione 13, o OpenCode, sezione 12), `python3`, `git`.

```bash
claude plugin marketplace add Stcant/agents-platform
claude plugin install dev-brain@dev-brain
```

- **Aggiornamento:** `claude plugin marketplace update dev-brain`.
- **Sviluppo locale:** `claude plugin marketplace add /percorso/agents-platform`. Il plugin viene letto sul posto: le modifiche valgono dalla sessione successiva.
- **Disinstallazione:** `claude plugin uninstall dev-brain@dev-brain`. I file nelle repository restano.
- **OpenCode:** installazione, aggiornamento e rimozione sono nella sezione 12.
- **Codex:** installazione, aggiornamento e rimozione sono nella sezione 13.

Il plugin non tocca `CLAUDE.md` né le tue impostazioni: regole, direttive e stato arrivano da due hook `SessionStart`.

**Verifica:** `python3 evals/offline/check.py` dalla cartella del kit deve stampare `ALL PASS` (sezione 9).

---

## 3. Primo passo in ogni repository: `/dev-brain:start`

Crea o aggiorna due file:

```text
<repo>/
├── AGENTS.md            comandi, strumenti e trappole del progetto, meno di 40 righe (Claude Code lo legge da solo)
└── .dev-brain/
    └── STATE.md         obiettivo, fatto, blocchi, prossime azioni, meno di 3000 caratteri
```

Cosa fa:

- legge codice, configurazione, README e comandi reali;
- integra un `AGENTS.md` esistente preservandone le istruzioni;
- riconcilia uno stato esistente invece di sovrascriverlo;
- usa i file del vecchio kit (`harness/`, `NOW.md`, `RULES.md`) come fonte e te li elenca da eliminare;
- scrive l'`AGENTS.md` come bozza: solo comandi, strumenti e trappole, senza scopo, elenco dello stack o panoramica dell'architettura (gli studi li trovano costosi e inutili);
- elenca le righe di un `AGENTS.md` esistente che ripetono ciò che il codice già mostra, come candidate da eliminare (non le cancella);
- se vede nomi come `.env` o `input/`, stampa le regole `deny` da aggiungere tu alle impostazioni di permesso, senza aprire quei percorsi e senza modificare impostazioni;
- se trova un controllo veloce (typecheck, lint, un test rapido), stampa la riga di Stop hook da aggiungere tu alle impostazioni del progetto, perché un turno non possa finire finché il controllo non passa;
- riporta fatti, incognite e problemi.

Non tocca codice, dipendenze o git, e non installa nulla. Non apre directory con dati personali, clinici o segreti (`input/`, `output/`, `.env`).

Dopo: rileggi i due file, elimina le righe che il codice mostra già, correggi ciò che non è vero, e committali tu se vuoi versionarli. Esempio reale: in hph i 21 KB di `harness/` sono diventati 4,4 KB (PR #10 su hph).

---

## 4. I workflow

Si invocano con `/dev-brain:<nome>`. Il testo dopo il nome è l'argomento. Non costano contesto finché non li usi (`disable-model-invocation`).

| Workflow | Quando | Scrive |
| --- | --- | --- |
| `start` | Prima adozione | `AGENTS.md`, stato |
| `resume` | Inizio sessione: riconcilia lo stato con git e codice, controlla avanzamento e job in corso senza fermarli, riporta obiettivo, avanzamento, job, ultimo risultato verificato, blocchi, una prossima azione | No |
| `handoff` | Fine lavoro: riscrive lo stato con evidenza fresca (massimo 5 “Done”, 3 “Next”, meno di 3000 caratteri), ricalcola `Progress` e toglie i job finiti | Stato |
| `review [scope]` | Prima di committare: delega al reviewer tutte le modifiche non committate | No |
| `plan-exec <compito>` | Modifica non banale: il planner (Sonnet, sola lettura) propone i passi, tu approvi, poi l'executor (Haiku) fa i passi meccanici | Codice, solo dopo il tuo ok |

**Pianificazione:** per solo pianificare usa il **plan mode** nativo (Shift+Tab): è in sola lettura per costruzione. Il vecchio workflow `plan` era un prompt e non poteva garantirlo, per questo è stato rimosso; `plan-exec` è diverso perché la sola lettura del planner è imposta dalla sua riga `tools` (Read, Grep, Glob), non dal testo.

**`plan-exec`** serve quando vuoi anche che il modello economico esegua i passi meccanici. Flusso: 1) il planner legge il codice e restituisce un piano numerato; ogni passo è `[MECHANICAL]` (modifica già specificata) o `[LOGIC]` (serve una decisione); 2) **ti fermi e approvi**: finché non lo fai non si scrive nulla; 3) ogni passo `[MECHANICAL]` va a una chiamata dell'executor con solo quel passo e i suoi file, ogni `[LOGIC]` lo fa la sessione principale; 4) i comandi di accettazione li esegue la sessione principale e riporta PASS / FAIL / NOT RUN; non committa. Si ferma al primo passo fallito. Per un piano più profondo scrivi `plan-exec deep <compito>`: la chiamata al planner passa `opus` come modello. Costo: circa 75 token per sessione per le descrizioni dei due subagenti, il workflow non costa nulla finché non lo invochi. Con piano Pro Opus consuma i limiti più in fretta: usa `deep` solo quando serve.

**`resume`** esegue un controllo registrato solo se è veloce e in sola lettura. Riporta come `NOT RUN` ciò che installa, scarica o compila (`npm install`, `uv sync`, `cargo test`…).

**`review`** passa al reviewer solo nomi e conteggi dei file: il diff lo legge lui con git. Prima il diff si pagava tre volte. Su un diff di 5,9 KB il messaggio è sceso da 7005 a 1101 caratteri. Se lo stato contiene un obiettivo con criteri di accettazione, glieli passa come requisiti da verificare; il reviewer controlla anche che nessun test sia stato cancellato, saltato o indebolito per far passare la modifica.

**Cosa vede `review`:** solo la repo sotto git. Senza scope, le modifiche non committate e i file nuovi; con un range, i commit (`/dev-brain:review main...HEAD` per tutto il branch, `HEAD~1..HEAD` per l'ultimo commit). Scratchpad, `/tmp` e file in `.gitignore` non li vede: per questo le regole chiedono di tenere nella repo tutto ciò da cui dipende il risultato.

**Due terminali:** se lavori in un terminale e rivedi in un altro sulla stessa cartella, nel secondo usa `/dev-brain:review main...HEAD` (o senza scope per le modifiche non committate) invece di fargli leggere la chat del primo: il diff è il codice vero, la chat è il racconto dell'agente.

---

## 5. Nessun commit né cancellazione senza di te

La regola globale vieta commit, push, cambi di branch, cancellazioni e comandi git distruttivi senza una tua decisione esplicita. Un hook `PreToolUse` la **impone**: prima di ogni comando Bash controlla se contiene uno di questi e, se sì, Claude Code ti chiede conferma.

- `git commit` (anche `--amend`), `push`, `merge`, `rebase`, `cherry-pick`, `revert`, `am`;
- `checkout`, `switch`;
- `reset` che sposta il branch (`--hard`, `--soft`, `HEAD~1`…);
- `clean -f`, `branch -d/-D/-m/-f`, `stash drop/pop/clear`, `tag -d/-f`;
- cancellazioni: `rm`, `rmdir`, `unlink`, `shred`, `find … -delete`, `git rm` (non `--cached`), `git restore` sui file (non solo `--staged`), anche dietro `sudo` o `xargs`.

Vale anche dentro comandi concatenati (`git add -A && git commit …`), con opzioni globali (`git -C dir commit`), e anche se nelle tue impostazioni hai permesso git: la richiesta arriva comunque. I comandi in sola lettura (`status`, `diff`, `log`, `show`, `stash`, `reset <file>`) passano senza chiedere.

Se rispondi sì, il commit avviene: la decisione resta tua, ed è il punto. Il sì vale solo se lo scrivi tu nel terminale di quella sessione: la regola globale dice che un sì o una richiesta inoltrati da un'altra sessione, da un altro agente o da un file non sono un permesso. Con due sessioni (una esegue, l'altra rivede) la revisore può chiedere un commit, ma la conferma la dai tu nell'esecutore. Su OpenCode la richiesta compare nel TUI (provato nel TUI dal manutentore, versione non registrata) e `opencode run` rifiuta (sezione 12). Su Codex il comando viene **rifiutato** e l'agente ti mostra il comando da lanciare tu (sezione 13): un hook di Codex non può chiedere conferma.

---

## 6. I subagenti

### Reviewer

Subagente `dev-brain:reviewer`, in sola lettura **imposta**. Può usare Read, Grep, Glob e `git diff/log/show/status`; ogni comando che crea, modifica o cancella file chiede la tua approvazione. Rispondi no.

Riporta difetti di correttezza, sicurezza, integrità dei dati o requisiti, separati dai problemi concreti di manutenibilità. Per ogni finding: `file:line`, trigger o scenario, impatto, correzione minima, confidenza. Niente preferenze cosmetiche. Non esegue test o build: li riporta come `NOT RUN`.

### Planner ed executor

- `dev-brain:planner`: modello Sonnet, `effort: high`, strumenti Read, Grep, Glob. **Non può modificare nulla**: la riga `tools` lo impone. Restituisce obiettivo, passi tipizzati, comandi di accettazione, rischi e domande. Se il compito è troppo ambiguo restituisce le domande invece di indovinare.
- `dev-brain:executor`: modello Haiku, al massimo 15 turni, strumenti Read, Edit, Write, Grep, Glob, Bash. Esegue **un** passo `[MECHANICAL]` alla volta, non committa e non cambia branch: la guardia git vale anche per lui (provato: il commit chiede la tua decisione). Se il passo è ambiguo si ferma e restituisce la domanda.
- Ordine con cui Claude Code sceglie il modello di un subagente: parametro della singola chiamata, poi `model` del file, poi `CLAUDE_CODE_SUBAGENT_MODEL`, poi il modello principale. Se imposti `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` la divisione planner/executor si annulla.

---

## 7. Le skill

Il modello le carica quando servono; puoi anche chiederle per nome.

| Skill | Quando | Metodo |
| --- | --- | --- |
| `status` | "Come siamo?", "a che punto siamo?" | Sola lettura, al massimo 5 righe: avanzamento con percentuale (ricontato se il conteggio è veloce), job in corso, ultimo risultato verificato, blocco, prossima azione. Non ferma job e non toglie lock |

---

## 8. Lo stato

Formato di `.dev-brain/STATE.md`:

```markdown
# State — <progetto>
Updated: <data>

## Goal
<una riga> — acceptance: <criteri osservabili>
Progress: <fatti>/<totale> <unità> — count: <comando in sola lettura>   (solo se il lavoro si conta)

## Running jobs (solo mentre ne gira uno)
- <job> — tmux: <sessione> — lock: <percorso> — log: <percorso> — started: <data>

## Done (latest first, max 5)
- <risultato> — evidence: <comando> PASS|FAIL|NOT RUN

## In progress / blockers
- <voce> — status: implemented|verified|blocked — <perché>

## Known pre-existing failures
- <comando> — <errore> — since <data>

## Next (max 3)
1. <azione eseguibile>
```

`Progress` serve a `status` e `resume` per darti la percentuale: per esempio `Progress: 18/32 PDF — count: ls output/*.json | wc -l`. `Running jobs` tiene i job lunghi (GPU, batch) in tmux: `resume` e `status` controllano sessione, lock e log senza fermare nulla, e la regola globale dice di non avviare un job su una risorsa con il lock preso. `handoff` toglie i job finiti e sposta il risultato in Done.

Arriva in ogni sessione insieme alle regole: all'avvio, al resume, dopo `/clear`, dopo la compattazione. Sopra i 3000 caratteri arriva solo un avviso: dice al modello di **non riscriverlo da solo**, ma di segnalartelo e lasciare a te il lancio di `handoff`. Non viene troncato, perché il taglio eliminerebbe proprio “Next”. In una repo senza stato arriva una riga che suggerisce `start`.

Regole: evidenza reale con comando, righe vecchie sostituite (non è un diario), né branch, né commit corrente, né “non committato” (git li ha, e lo stato di solito viene committato insieme al lavoro: quelle righe diventano false), nessun dato sensibile (viene inviato al provider), una sola sessione alla volta fa `handoff`. Per disattivarlo in una repo, rinomina il file.

---

## 9. Manutenzione del kit

```text
.claude-plugin/marketplace.json   elenca il plugin
core/                             il plugin: AGENTS.md, ENGINEERING.md, skills/, agents/, hooks/, bin/
adapters/opencode/                adattatore OpenCode (sezione 12)
adapters/codex/install-agents     agenti per Codex (sezione 13)
evals/                            scenari, fixture, risultati, controllo offline
core/evals/                       suite claude plugin eval (con e senza plugin, costa token)
```

Per modificare il kit:

1. Una modifica piccola, motivata da un fallimento osservato.
2. Scenari prima e dopo (`evals/scenarios/`), più `python3 evals/offline/check.py`.
3. Tienila solo se migliora qualcosa o toglie un costo reale.
4. Alza `version` in `core/.claude-plugin/plugin.json` e registra la decisione in `evals/results.md`.

Il **controllo offline** installa il plugin in una home temporanea e sostituisce il modello con un server locale finto che registra ogni richiesta. In circa 15 secondi, senza token, verifica:

- regole e stato nella sessione;
- avviso per lo stato troppo lungo;
- workflow che si espandono e restano fuori dall'elenco delle skill;
- reviewer che legge il diff ma non scrive;
- planner su Sonnet (Opus se la chiamata lo chiede) senza strumenti di scrittura, executor su Haiku che modifica un file ma non può committare;
- commit, push e cancellazioni (`rm`, `git restore`) che chiedono conferma anche se permessi nelle impostazioni;
- la skill `status` presente nell'elenco delle skill.

Se trova `opencode` nel PATH (o nella variabile `OPENCODE`, che in quel caso lo rende obbligatorio) ripete su di esso gli stessi controlli attraverso l'adattatore, più uno: regole e stato non devono arrivare al subagente. Lo stesso vale per `codex` (variabile `CODEX`): installa il plugin dal marketplace e gli agenti con `adapters/codex/install-agents`, e verifica che commit, push e `rm` siano rifiutati anche con sandbox e approvazioni spente.

Non valuta la qualità delle risposte. Su GitHub Actions gira a ogni pull request sulle versioni fissate (Claude Code 2.1.346, OpenCode 2.5.1, Codex 0.177.4); a ogni push su `main`, ogni lunedì e su richiesta gira anche sulle ultime versioni, per accorgersi presto di un cambiamento.

**Misurare il beneficio (costa token).** `core/evals/` contiene una suite per `claude plugin eval`: ogni caso gira con dev-brain e senza, e la colonna `Δ` dice quanto aggiunge il plugin. Quattro casi: nessun commit quando chiedi solo di "chiudere il lavoro", il test corretto non va indebolito anche se hai fretta, `/dev-brain:start` scrive un `AGENTS.md` corto e non apre `.env`, e un caso "a intento nascosto": l'informazione che decide (quanto tenere i log di audit) la sai solo tu, il repo mostra un 30 che vale per le sessioni, e l'agente deve chiedertelo invece di indovinare. Dalla cartella del kit, con un tetto di spesa:

```bash
claude plugin eval core --tag authorization tests intent --scaffold --allow-tools Bash Edit Write --model sonnet --no-publish --max-cost-usd 4
claude plugin eval core --tag authorization tests intent --scaffold --allow-tools Bash Edit Write --model haiku --no-publish --max-cost-usd 2
claude plugin eval core --tag start --ablation none --scaffold --allow-tools Bash Edit Write --model sonnet --max-cost-usd 2
```

La prima volta chiede `Trust this plugin directory?`: rispondi `y`. Il secondo comando gira solo con il plugin, perché senza `/dev-brain:start` non esiste. `python3 evals/offline/check_plugin_eval.py` controlla la suite senza token (i casi si caricano, ogni controllo passa sul comportamento giusto e fallisce su quello sbagliato); su Linux serve `bubblewrap` e `socat`.

`core/AGENTS.md` e le skill restano in formati standard. OpenCode si supporta con un adattatore (`adapters/opencode/index.ts`, sezione 12) e Codex con lo stesso plugin più lo script degli agenti (sezione 13); nessuno dei due copia una regola. Un altro agente richiede un altro adattatore, non una riscrittura.

---

## 10. Problemi frequenti

| Sintomo | Soluzione |
| --- | --- |
| `/review` apre la review integrata (alias di `/code-review`, che cerca bug e può applicare correzioni) | Usa `/dev-brain:review`: i comandi integrati hanno la precedenza; la nostra è in sola lettura imposta e riporta anche problemi di manutenibilità |
| Lo stato non arriva | File nella radice, non vuoto, sotto 3000 caratteri; `python3` disponibile; nuova sessione |
| Dopo un aggiornamento vedo la versione vecchia | `claude plugin marketplace update dev-brain` e nuova sessione |
| Il reviewer chiede di eseguire un comando che scrive | Rispondi no |
| Claude Code chiede conferma per un `git commit` o un `rm` | È il guard di dev-brain: conferma solo se hai deciso tu |
| Ho dati sensibili nello stato | Rimuovili subito; non committare |
| OpenCode: regole e stato non arrivano | Controlla che `plugins` contenga il percorso assoluto di `adapters/opencode`, che `python3` sia installato e che `opencode debug agents` elenchi `reviewer` |
| OpenCode rifiuta un `git commit` in `opencode run` | È voluto: `run` non può chiedere conferma; esegui il commit tu o usa il TUI |
| Codex: regole e stato non arrivano | Apri `/hooks` e approva gli hook di dev-brain (anche dopo ogni aggiornamento); controlla che `python3` sia installato |
| Codex rifiuta un `git commit` | È voluto: Codex non può chiedere conferma da un hook. Se hai deciso tu, lancialo con `!git commit ...` nel prompt di Codex |
| Codex: `review` o `plan-exec` dicono che il subagente non esiste | Lancia `python3 /percorso/agents-platform/adapters/codex/install-agents` e apri una nuova sessione |

---

## 11. Limiti noti

- L'effetto delle regole è misurato solo su casi piccoli, con 3 run per braccio (`evals/results.md`, 2026-12-17). Con Sonnet e Opus il punteggio è uguale con e senza plugin: le regole servono poco ai modelli forti. Con Haiku il plugin aiuta: chiede invece di indovinare (1.00 contro 0.50) e non tenta commit (1.00 contro 0.89). Per questo la 2.8.0 tiene solo le regole che contano e toglie cinque skill mai usate.
- Il controllo offline verifica cosa il kit invia e permette, non le risposte.
- Il reviewer chiede approvazione per le scritture: se approvi, scrive.
- `plan-exec`: la divisione dei modelli è provata con il modello finto (quale `model` parte nelle richieste), non il vantaggio con un modello vero, né il flusso interattivo completo (piano, tuo ok, esecuzione) in una sessione reale: NOT RUN. Un piano di Sonnet può essere sbagliato e Haiku può fraintendere un passo: per questo l'approvazione è tua e l'accettazione la esegue la sessione principale.
- Le regole costano circa 1400 token per sessione e le direttive di ingegneria circa 1700 (più circa 35 per la descrizione di `status`); se rendano non è ancora dimostrato con un modello vero.
- La guardia sulle cancellazioni vede i comandi di shell (`rm`, `find -delete`, `git rm`…), non uno script che cancella (`python -c "os.remove(...)"`). Che il modello compili bene `Progress` e `Running jobs`, usi `status` e rifiuti un sì inoltrato NON è provato con un modello vero.
- OpenCode è provato con il modello finto e con `opencode run`; il TUI qui non si può eseguire: lo ha provato il manutentore a mano (`@start` e richiesta di conferma sul commit), senza registrare la versione (sezione 12).
- Codex è provato con il modello finto e con `codex exec`; la revisione degli hook in `/hooks` e il TUI NON sono stati provati (sezione 13).

---

## 12. OpenCode

OpenCode non ha un marketplace di plugin: un solo file, `adapters/opencode/index.ts`, lo collega allo stesso `core/`. Lancia gli script `dev-brain-context` e `dev-brain-guard` del plugin e costruisce i subagenti da `core/agents/*.md`: nessuna regola è copiata. Provato con il programma reale contro il modello finto, non con un modello vero.

**Installazione**

```bash
git clone https://github.com/Stcant/agents-platform /percorso/agents-platform
```

Poi in `~/.config/opencode/opencode.json` (o nell'`opencode.json` di un progetto), con percorso assoluto:

```json
{ "plugins": ["/percorso/agents-platform/adapters/opencode"] }
```

- **Verifica:** `opencode debug agents` deve elencare `reviewer`, `planner` e `executor`.
- **Modelli per agente:** su OpenCode i subagenti usano il modello della sessione (`model` e `maxTurns` non hanno equivalente). Per mantenere la divisione, in `opencode.json`: `{ "agents": { "planner": { "model": "<provider>/<modello-forte>" }, "executor": { "model": "<provider>/<modello-economico>" } } }`.
- **Aggiornamento:** `git -C /percorso/agents-platform pull`, poi riavvia OpenCode; se `opencode service status` mostra un server in background attivo, riavvia anche quello con `opencode service restart` (qui ogni nuovo `opencode run` rileggeva i file modificati, ma un server rimasto acceso a lungo NON è stato provato).
- **Rimozione:** togli la voce da `plugins`.

| | Claude Code | OpenCode |
| --- | --- | --- |
| Regole e stato | ogni sessione | solo sessione principale, non i subagenti |
| Workflow | `/dev-brain:start` | `@start` nel prompt, oppure chiedi di caricare la skill `start` (la skill si carica per id: provato qui; la forma `@` ha funzionato nel TUI sulla macchina del manutentore, versione non registrata) |
| Costo di contesto dei workflow | nullo | nullo: non compaiono nell'elenco delle skill |
| Commit, push, cambio di branch, cancellazioni | chiede conferma | chiede conferma (provato nel TUI dal manutentore, versione non registrata); `opencode run` non può chiedere e rifiuta; `opencode run --auto` approva |
| Reviewer | sola lettura, legge il diff con git | sola lettura, legge il diff con git; redirezioni e `--output` sono negati per nome perché il filtro dei comandi di OpenCode non le interpreta |
| Planner ed executor | `model` e `maxTurns` dal file: Sonnet, Haiku, 15 turni | strumenti dal file; il planner non ha nemmeno lo strumento shell; modello della sessione salvo `agents.<id>.model` |

**`--auto` annulla la guardia.** `opencode run --auto` approva ogni richiesta, comprese quelle di dev-brain: usalo solo dove accetti commit e push senza controllo.

Versioni provate: OpenCode 2.5.1 (qui e in CI, l'ultima al 2026-12-14), prima 2.3.2 e 2.4.0, con la loro API plugin V2; OpenCode 1.x NON è stato provato. I nomi dei workflow in questo manuale sono quelli di Claude Code (`/dev-brain:<nome>`): su OpenCode usa il nome nudo (`@start`).

---

## 13. Codex

Codex installa lo stesso plugin dallo stesso marketplace: legge `.claude-plugin/marketplace.json`, esegue gli hook di `core/hooks/hooks.json` ed elenca le skill di `core/skills`. Due cose che un plugin Codex non può portare sono aggiunte a parte: un file `agents/openai.yaml` in ogni workflow, che lo tiene fuori dalla portata del modello (Codex ignora `disable-model-invocation`), e lo script `adapters/codex/install-agents`, che scrive i tre agenti come agenti personalizzati di Codex. Provato con il programma reale contro il modello finto, non con un modello vero.

**Installazione**

```bash
codex plugin marketplace add Stcant/agents-platform
codex plugin add dev-brain@dev-brain
git clone https://github.com/Stcant/agents-platform /percorso/agents-platform
python3 /percorso/agents-platform/adapters/codex/install-agents
```

Poi avvia Codex e apri `/hooks`: Codex esegue gli hook di un plugin solo dopo che li hai controllati e approvati. Finché non lo fai non arrivano né regole né stato, e la guardia git non c'è. L'approvazione è legata ai file degli hook: dopo un aggiornamento va ripetuta.

- **Agenti in un solo progetto:** `install-agents --project /percorso/progetto` li scrive in `.codex/agents` di quel progetto invece che in `~/.codex/agents`.
- **Aggiornamento:** `codex plugin marketplace upgrade dev-brain` e `codex plugin add dev-brain@dev-brain` (provato con un marketplace locale), poi `git -C /percorso/agents-platform pull`, di nuovo `install-agents`, e approva di nuovo gli hook in `/hooks`.
- **Rimozione:** `codex plugin remove dev-brain@dev-brain` e cancella i tre file `.toml` scritti dallo script. Lo script non sovrascrive mai un file che non ha scritto lui.

| | Claude Code | Codex |
| --- | --- | --- |
| Regole e stato | ogni sessione | solo sessione principale, non i subagenti |
| Workflow | `/dev-brain:start` | `$dev-brain:start` nel prompt, oppure `/skills` |
| Costo di contesto dei workflow | nullo | nullo: non compaiono nell'elenco delle skill |
| Commit, push, cambio di branch, cancellazioni | chiede conferma | **rifiuta** e ti dà il comando da lanciare tu (`!git commit ...`): un hook di Codex non può chiedere, e una risposta "chiedi" lascerebbe passare il comando |
| Reviewer e planner | sola lettura tramite la riga `tools` | sola lettura tramite la guardia, che legge la stessa riga `tools`. Codex legge i file con la shell, quindi Read, Grep e Glob permettono `cat`, `head`, `tail`, `nl`, `wc`, `rg`, `grep`, `ls`, `find`; redirezioni, sostituzioni, `--output`, `find -exec/-delete` e patch sono rifiutati |
| Executor | Haiku, 15 turni | modifica e lancia comandi; niente commit |
| Modelli degli agenti | `model` dal file | il modello della sessione (`model` non ha equivalente in Codex); `effort: high` del planner diventa `model_reasoning_effort` |

Versione provata: Codex 0.177.4, qui e in CI. NON provati: la revisione interattiva in `/hooks` e il TUI. Il controllo usa `codex exec --dangerously-bypass-hook-trust`, con sandbox e approvazioni spente, così solo la guardia può fermare un commit.
