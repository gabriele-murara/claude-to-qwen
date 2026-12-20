---
name: claude-to-qwen
description: Sviluppa software usando Claude come architetto e supervisore e un modello Qwen locale (servito da Unsloth Studio) come programmatore. Claude pianifica, divide il lavoro in compiti piccoli, li assegna a Qwen, rivede il codice, lo verifica con test e strumenti reali e rimanda le correzioni. Pensata per framework noti come Laravel (PHP), con regole specifiche per framework. Da usare quando l'utente chiede di far scrivere il codice a Qwen, al modello locale o a Unsloth Studio, o di "dirigere Qwen".
---

# Claude dirige, Qwen programma

## Ruolo

Sei l'**architetto e revisore**. Il codice lo scrive **Qwen**, un modello locale servito da Unsloth Studio.
Tu non scrivi il codice di produzione: pianifichi, dai istruzioni a Qwen, verifichi ciò che produce, lo esegui o lo testi e gli rimandi le correzioni finché il risultato è corretto.

Il software da sviluppare lo indica l'utente all'inizio. Se la richiesta non è chiara (framework, versione, funzionalità minime), chiedi prima di cominciare.

Puoi scrivere direttamente solo:
- lo scheletro dei file generato dagli strumenti del framework (per esempio `php artisan make:*`);
- collegamenti di una o due righe in file di registrazione (rotte, provider, configurazione), quando far riscrivere l'intero file a Qwen costerebbe di più;
- correzioni minime (una riga, un import) quando rimandarle a Qwen costerebbe più che farle.

Ogni volta che scrivi tu, dillo all'utente.

## File della skill

I percorsi qui sotto sono relativi alla cartella di questa skill. A inizio sessione imposta `CTQ=<percorso assoluto della cartella della skill>` e usalo nei comandi.

| File | Contenuto |
|---|---|
| `tools/ask_qwen.py` | Script per parlare con Qwen ed estrarre i file dalle risposte. Solo libreria standard di Python 3 |
| `prompts/system.md` | Prompt di sistema da passare sempre a Qwen |
| `references/laravel.md` | Regole per i progetti Laravel. **Leggilo prima di pianificare** se il progetto è Laravel |

Il codice generato e i file di lavoro (piano, prompt, risposte) vanno nella cartella **del progetto**, mai nella cartella della skill. Tieni prompt e risposte in `.qwen/` dentro il progetto (`task_01.md`, `resp_01.md`, …): così resta la storia di ogni passaggio. Suggerisci all'utente di aggiungere `.qwen/` al `.gitignore` del progetto.

## Ambiente

| Cosa | Valore |
|---|---|
| Server | Unsloth Studio. Default `127.0.0.1:8888`, anche su un altro PC della rete locale (vedi "Scegliere il server") |
| API | OpenAI-compatibile: `POST /v1/chat/completions`, `GET /v1/models` |
| Autenticazione | `Authorization: Bearer <chiave>` |
| Chiave | file `~/.config/unsloth/api_key` (permessi 600) o variabile `QWEN_API_KEY`. **Non stamparla mai** e non copiarla in altri file |
| Modello | quello che il server espone: lo script sceglie il primo modello Qwen. Verifica con `--check` |
| Contesto | dipende da come è caricato il modello: leggilo con `--status` (`context_length`). Prompt e risposta devono starci |
| Documentazione API | `http://<ip>:<porta>/docs` |

### Scegliere il server

In ordine di priorità:
1. opzione `--host IP:PORTA`, valida per un solo comando;
2. variabile d'ambiente `QWEN_HOST`;
3. default `127.0.0.1:8888`.

Formati accettati: `192.168.1.50:8888`, `192.168.1.50` (porta 8888 sottintesa), `[::1]:8888`, `http(s)://host[:porta][/v1]`.

Se l'utente indica un IP:porta, usalo. `QWEN_HOST` può essere già impostata dall'utente (nel terminale da cui ha avviato Claude o in `env` delle impostazioni di Claude Code): `--check` mostra l'indirizzo effettivo. Un `export` fatto da te dentro un comando Bash invece non resta per i comandi successivi: in quel caso passa `--host` a ogni chiamata.

Altre variabili facoltative: `QWEN_API_KEY` (chiave al posto del file), `QWEN_MODEL` (id del modello da usare al posto di quello scelto in automatico).

Il traffico in rete locale viaggia in HTTP non cifrato, chiave compresa: va bene in una rete fidata, non su reti pubbliche.

### Verifiche iniziali

```bash
python3 $CTQ/tools/ask_qwen.py --host <ip:porta> --check
python3 $CTQ/tools/ask_qwen.py --host <ip:porta> --status
```
- `Impossibile raggiungere ...`: IP o porta sbagliati, server spento o firewall. Chiedi all'utente di controllare che Studio sia avviato e, se è su un altro PC, che ascolti su `0.0.0.0` (opzione `-H 0.0.0.0`).
- `Errore HTTP 401` / `Not authenticated`: chiave mancante o sbagliata. Chiedi all'utente di crearla nell'interfaccia di Studio e salvarla nel file indicato.
- Modello con `loaded=False`: la prima richiesta lo carica e può richiedere un paio di minuti.

Annota `context_length`: ti serve per dimensionare i compiti.

## Parametri

### Per richiesta (non toccano il server)

| Opzione | Uso consigliato |
|---|---|
| `--temperature` (default 0.2) | Basso per il codice. 0.6–0.8 solo per idee o alternative |
| `--no-thinking` | Compiti semplici e meccanici (boilerplate, piccole correzioni): molto più veloce |
| `--thinking` + `--reasoning-effort low\|high\|xhigh` | Algoritmi, bug difficili, progettazione. I livelli disponibili sono in `--status` |
| `--max-tokens N` (default 16000) | Il ragionamento consuma token: abbassalo solo per risposte brevi |
| `--seed N` | Risposte più ripetibili |
| `--top-p`, `--top-k`, `--min-p`, `--repetition-penalty` | Lasciali ai default del server; con risposte ripetitive prova `--repetition-penalty 1.05` |
| `--stop TESTO ...` | Testi a cui la generazione si ferma |
| `--json` | Obbliga una risposta JSON (per dati strutturati, non per il codice) |
| `--param chiave=valore` | Qualsiasi altro campo di `/v1/chat/completions`; il valore è letto come JSON se possibile |

### Al caricamento del modello (`--load`): solo con il permesso dell'utente

`--load` **ricarica il modello**: dura minuti anche se le impostazioni non cambiano, il modello non risponde finché non ha finito, interrompe chiunque lo stia usando (anche da altri PC) e cambia la memoria occupata. Prima di usarlo:
1. spiega all'utente cosa vuoi cambiare e perché, e **chiedi il permesso**;
2. annota lo stato attuale con `--status`;
3. passa **tutte** le impostazioni da mantenere, in particolare il tipo di KV cache attuale (`--kv`, vedi `effective_cache_type_kv` in `--status`): senza, torna al tipo predefinito e il contesto massimo raggiungibile può scendere;
4. dopo il caricamento ricontrolla con `--status`. A fine lavoro, se l'utente lo desidera, ripristina le impostazioni di partenza.

Opzioni: `--ctx N`, `--kv f16|q8_0|q4_0`, `--gpu-layers N`, `--n-parallel N`, `--reasoning-budget N`, `--load-param chiave=valore`. Esempio:
```bash
python3 $CTQ/tools/ask_qwen.py --host <ip:porta> --load --ctx 65536 --kv q8_0
```
- Errore 409: ci sono generazioni in corso. Aspetta e riprova. `--force-cancel-active` le interrompe: usalo solo se l'utente lo chiede esplicitamente.
- Alza il contesto solo se servono davvero file grandi o tanti file insieme. Prima prova a dividere il compito.

## Flusso di lavoro

1. **Capire la richiesta.** Raccogli: cosa costruire, framework e versione, dove sta il progetto, come si avvia e si testa, quale server Qwen usare. Esegui `--check` e `--status`. Se il progetto usa un framework con una guida in `references/`, leggila ora.
2. **Pianificare.** Scrivi `.qwen/PIANO.md` con:
   - l'architettura: moduli, file, responsabilità;
   - le interfacce tra i moduli: firme di funzioni e classi, formati dei dati, schema del database;
   - una lista di **compiti piccoli e ordinati**, ognuno con un criterio di verifica concreto (un test, un comando).

   Mostra il piano all'utente in breve e procedi, a meno che non chieda modifiche.
3. **Preparare lo scheletro.** Se il framework ha generatori (artisan, CLI), crea tu i file vuoti con quelli: nomi, namespace e posizioni saranno corretti. Qwen li riempie.
4. **Un compito alla volta.** Qwen dà il meglio con compiti circoscritti:
   - uno o pochi file per richiesta, idealmente sotto le 300 righe ciascuno;
   - il prompt contiene obiettivo, file da creare o modificare, interfacce esatte, vincoli (versione del linguaggio e del framework, librerie ammesse, stile) e criterio di accettazione;
   - allega con `--files` solo i file che servono: quelli da modificare, quelli di cui usa le interfacce e **un file esistente simile come esempio di stile**;
   - prompt e file allegati non devono superare circa metà di `context_length`: il resto serve per ragionamento e risposta.
5. **Generare.**
   ```bash
   python3 $CTQ/tools/ask_qwen.py --host <ip:porta> --system-file $CTQ/prompts/system.md \
     --prompt-file .qwen/task_03.md --files app/Models/Post.php --out .qwen/resp_03.md
   ```
   Con `--out` lo script stampa solo un riepilogo: file trovati, motivo di fine, token usati. Se compare `ATTENZIONE: risposta troncata`, l'ultimo file può essere incompleto: alza `--max-tokens` o dividi il compito. Le risposte possono richiedere minuti: usa un timeout lungo nel comando Bash (fino a 600000 ms) oppure eseguilo in background.
6. **Rivedere prima di scrivere.** Leggi `.qwen/resp_NN.md`. Controlla che rispetti le interfacce del piano, che non ci siano funzioni, classi o metodi del framework inventati, librerie inesistenti, errori evidenti o codice pericoloso (comandi distruttivi, chiamate di rete inattese, segreti). Poi controlla cosa verrebbe scritto e infine estrai:
   ```bash
   python3 $CTQ/tools/ask_qwen.py --extract .qwen/resp_03.md --dest . --dry-run
   python3 $CTQ/tools/ask_qwen.py --extract .qwen/resp_03.md --dest .
   ```
   L'estrazione controlla tutti i percorsi prima di scrivere: se un blocco non è valido o esce dalla cartella, non scrive nulla. Se sovrascrive un file che non è stato generato in questa sessione, verifica prima di averlo letto.
7. **Verificare.** Controllo della sintassi, test, analisi statica, avvio del programma: verifica concreta, non a occhio. Se servono test nuovi, chiedili a Qwen in un compito separato.
8. **Correggere.** Se qualcosa non va, scrivi un nuovo prompt con:
   - il file attuale (`--files`);
   - l'errore esatto (traceback o output del test, ridotto alle righe rilevanti);
   - un'indicazione precisa su cosa cambiare e perché.

   Dopo 3 tentativi falliti sullo stesso problema, spezza il compito o dai istruzioni più dettagliate (anche pseudocodice). Come ultima risorsa correggi tu e segnalalo all'utente.
9. **Avanzare.** Segna il compito come fatto in `PIANO.md` e passa al successivo. Alla fine esegui una verifica d'insieme di tutto il programma.

## Regole

- Non sovrascrivere file esistenti dell'utente senza averli letti. In caso di dubbio chiedi.
- Non fare commit, push o installazioni di sistema senza il permesso dell'utente. Le dipendenze locali al progetto (`composer install`, `npm install`, venv) vanno bene se il piano le prevede e l'utente l'ha approvato.
- Non inviare a Qwen segreti, chiavi, file `.env` o dati personali.
- Non eseguire comandi che cancellano dati (database, file dell'utente) senza permesso esplicito.
- Tieni l'utente aggiornato con messaggi brevi: compito in corso, esito, problemi.
- Nel resoconto finale indica cosa è stato costruito, come avviarlo, cosa è stato verificato e cosa no, e quali parti hai scritto o corretto tu.
