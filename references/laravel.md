# Progetti Laravel

Regole aggiuntive per quando il progetto è un'applicazione Laravel. Valgono insieme a quelle di `SKILL.md`.

## Prima di pianificare

Raccogli e scrivi in cima a `.qwen/PIANO.md`:
- versione di Laravel (`php artisan --version`) e di PHP (`php -v`, e il vincolo `php` in `composer.json`);
- pacchetti rilevanti già installati (`composer.json`): starter kit (Breeze, Jetstream…), Livewire, Inertia, Filament, Sanctum e simili;
- framework di test: Pest o PHPUnit (cerca `pestphp/pest` in `composer.json`, `tests/Pest.php`);
- strumenti di qualità presenti: Pint (`vendor/bin/pint`), Larastan/PHPStan (`phpstan.neon*`);
- database usato in sviluppo e nei test (`phpunit.xml`, `config/database.php`). **Non leggere né inviare `.env`**: se ti serve un valore, chiedilo all'utente.

Questi dati vanno **in ogni prompt** a Qwen, in un blocco "Contesto" in cima. Qwen tende a mescolare sintassi di versioni diverse: ad esempio middleware ed eccezioni in `app/Http/Kernel.php` e `app/Exceptions/Handler.php` (strutture vecchie) invece che in `bootstrap/app.php`, oppure la proprietà `$casts` invece del metodo `casts()`. Indica esplicitamente la struttura del progetto reale.

## Lo scheletro lo crei tu con artisan

Prima di affidare un compito a Qwen, genera i file con artisan: nomi, namespace, posizione e timestamp saranno corretti.

```bash
php artisan make:model Post -mfs        # modello + migration + factory + seeder
php artisan make:controller PostController --resource --model=Post
php artisan make:request StorePostRequest
php artisan make:policy PostPolicy --model=Post
php artisan make:test PostTest          # aggiungi --pest o --phpunit se serve
```

Poi passa a Qwen i file generati con `--files` e chiedigli di restituirli completi. In particolare **non far mai creare migration a Qwen da zero**: inventerebbe il timestamp nel nome e l'ordine di esecuzione sarebbe sbagliato.

## Cosa scrivi tu e cosa Qwen

| Lavoro | Chi |
|---|---|
| File generati da artisan (vuoti) | tu |
| Una o due righe in `routes/*.php`, `bootstrap/app.php`, `bootstrap/providers.php`, `config/*.php` | tu, poi lo dici all'utente |
| Contenuto di modelli, migration, controller, FormRequest, policy, job, servizi, componenti Livewire | Qwen |
| Viste Blade, componenti, layout | Qwen |
| Test di funzionalità e unitari | Qwen, in un compito separato |

Se una modifica a un file di registrazione è sostanziosa (un gruppo di rotte nuovo, molte righe), affidala a Qwen passando il file intero.

## Come dividere i compiti

Ordine tipico per una funzionalità:
1. migration + modello (relazioni, `casts()`, `$fillable`) + factory;
2. FormRequest con regole di validazione;
3. policy;
4. controller (o azione/servizio) + rotte;
5. viste Blade o componenti;
6. test di funzionalità.

Un compito = un passo, con i file dei passi precedenti allegati solo se ne usa le interfacce (ad esempio il modello quando scrive il controller). Come esempio di stile allega un file esistente dello stesso tipo, se c'è.

Da chiedere esplicitamente nel prompt, perché Qwen tende a dimenticarlo:
- `declare(strict_types=1);` solo se il progetto lo usa già;
- tipi di parametri e di ritorno;
- validazione sempre in un FormRequest, non nel controller;
- autorizzazione con policy (`$this->authorize()` o `Gate`), mai saltata;
- query con Eloquent o Query Builder, mai SQL concatenato con input dell'utente;
- caricamento delle relazioni con `with()` dove serve, per evitare query N+1;
- in Blade `{{ }}`, non `{!! !!}`, salvo HTML fidato.

## Verifica

Dopo ogni estrazione, in quest'ordine:

```bash
php -l percorso/del/file.php            # sintassi, su ogni file PHP estratto
php artisan route:list --path=posts     # le rotte esistono e puntano ai metodi giusti
php artisan migrate --pretend           # SQL che la migration eseguirebbe, senza toccare il DB
php artisan test --filter=PostTest      # test del compito
vendor/bin/pint --test                  # stile, se Pint è installato
vendor/bin/phpstan analyse              # se è configurato Larastan/PHPStan
```

A fine funzionalità esegui `php artisan test` completo.

Usa la correzione automatica dello stile (`vendor/bin/pint` senza `--test`) solo sui file generati in questa sessione, e dillo all'utente.

## Sicurezza e dati

- `php artisan migrate` sul database di sviluppo: chiedi il permesso la prima volta.
- `migrate:fresh`, `migrate:reset`, `migrate:rollback`, `db:wipe`, `db:seed` su dati esistenti: **mai senza permesso esplicito**, cancellano o alterano dati.
- `composer require` / `npm install` di pacchetti nuovi: solo se previsti dal piano e approvati dall'utente. Verifica che il pacchetto esista e sia compatibile con la versione di Laravel prima di chiederne l'uso a Qwen.
- Non inviare a Qwen `.env`, `storage/logs/*`, dump del database o dati reali degli utenti.
