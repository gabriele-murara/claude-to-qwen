# claude-to-qwen

[English](README.md) | **Italiano**

Una skill per Claude che divide lo sviluppo software tra due modelli:

- **Claude** fa l'architetto e il supervisore: pianifica, divide il lavoro in compiti piccoli, rivede il codice e lo verifica con test e strumenti reali;
- **Qwen**, un modello locale servito da [Unsloth Studio](https://unsloth.ai), fa il programmatore e scrive il codice.

Lo scopo è far generare la maggior parte del codice a un modello locale, tenendo Claude sulle parti dove conta di più: progettazione, revisione e verifica. È pensata per framework noti e ha regole specifiche per **Laravel** (`references/laravel.md`).

## Requisiti

- Claude Code (o un altro ambiente in cui Claude può eseguire comandi e **raggiungere il server di Qwen in rete**);
- Python 3.8 o successivo (lo script usa solo la libreria standard);
- Unsloth Studio avviato con un modello Qwen, sullo stesso PC o su un altro della rete locale;
- una chiave API di Unsloth Studio, salvata in `~/.config/unsloth/api_key` (permessi 600) o nella variabile `QWEN_API_KEY`.

> Gli ambienti di Claude che eseguono il codice in una sandbox nel cloud (Claude sul web, alcune configurazioni dell'app desktop) di solito **non raggiungono** `127.0.0.1` né la tua rete locale. In quel caso la skill si carica, ma non riesce a parlare con Qwen.

## Installazione

Copia o clona la cartella tra le skill di Claude Code, con il nome `claude-to-qwen`:

```bash
# per tutti i progetti
git clone https://github.com/gabriele-murara/claude-to-qwen ~/.claude/skills/claude-to-qwen
# oppure solo per un progetto
git clone https://github.com/gabriele-murara/claude-to-qwen .claude/skills/claude-to-qwen
```

Per le app che importano una skill da zip, comprimi la cartella in modo che `SKILL.md` stia nella radice dell'archivio (o in una sola cartella `claude-to-qwen/`).

## Uso

Chiedi a Claude, per esempio:

> Usa Qwen sul server 192.168.1.50:8888 per aggiungere al mio progetto Laravel una gestione degli articoli con CRUD, validazione e test.

Claude controlla la connessione, scrive un piano in `.qwen/PIANO.md` nel progetto, crea lo scheletro con `artisan`, assegna i compiti a Qwen uno alla volta, rivede e verifica ogni risultato. Prompt e risposte restano in `.qwen/` nel progetto: aggiungi la cartella al `.gitignore` del progetto se non vuoi versionarla.

Lo script si può usare anche a mano:

```bash
python3 tools/ask_qwen.py --host 192.168.1.50:8888 --check
python3 tools/ask_qwen.py --host 192.168.1.50:8888 --status
python3 tools/ask_qwen.py --host 192.168.1.50:8888 --system-file prompts/system.md \
  --prompt-file task.md --files app/Models/Post.php --out risposta.md
python3 tools/ask_qwen.py --extract risposta.md --dest . --dry-run
python3 tools/ask_qwen.py --help
```

L'indirizzo del server si passa con `--host` o si imposta nella variabile d'ambiente `QWEN_HOST` (default `127.0.0.1:8888`). `QWEN_MODEL` sceglie un modello preciso al posto del primo modello Qwen esposto dal server.

## Struttura

```
claude-to-qwen/
├── SKILL.md              # istruzioni per Claude (flusso di lavoro, parametri, regole)
├── references/
│   └── laravel.md        # regole per i progetti Laravel, lette solo quando servono
├── prompts/
│   └── system.md         # prompt di sistema per Qwen
└── tools/
    └── ask_qwen.py       # client per Unsloth Studio ed estrazione dei file
```

Per aggiungere un altro framework, crea `references/<framework>.md` sul modello di `laravel.md` e citalo nella tabella "File della skill" di `SKILL.md`.

## Sicurezza

- La chiave API non viene mai stampata né copiata dalla skill.
- In rete locale il traffico verso Unsloth Studio è HTTP non cifrato, chiave compresa: usalo solo su reti fidate.
- L'estrazione dei file rifiuta i percorsi fuori dalla cartella di destinazione e non scrive nulla se un blocco non è valido.
- Claude non invia a Qwen file `.env`, segreti o dati personali, e chiede il permesso prima di comandi che cancellano dati, installano pacchetti o ricaricano il modello.

## Licenza

[MIT](LICENSE)
