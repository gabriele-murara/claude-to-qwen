#!/usr/bin/env python3
"""Invia un prompt a Qwen (Unsloth Studio) e stampa o salva la risposta.

Uso:
  ask_qwen.py [--host IP:PORTA] --prompt-file task.md [--system-file system.md] [--files a.py b.py] [--out risposta.md]
              [--temperature T] [--top-p P] [--top-k K] [--min-p M] [--repetition-penalty R]
              [--max-tokens N] [--seed S] [--stop TESTO ...] [--no-thinking | --thinking]
              [--reasoning-effort low|high|xhigh] [--json] [--param chiave=valore ...]
  ask_qwen.py [--host IP:PORTA] --check                 # connessione, chiave e modelli disponibili
  ask_qwen.py [--host IP:PORTA] --status                # impostazioni del modello caricato
  ask_qwen.py [--host IP:PORTA] --load [--ctx N] [--kv q8_0] [--gpu-layers N] [--n-parallel N]
              [--reasoning-budget N] [--load-param chiave=valore ...] [--force-cancel-active]
                                                        # RICARICA il modello con nuove impostazioni
  ask_qwen.py --extract risposta.md --dest ./src [--dry-run]
                                                        # scrive i file dai blocchi "### FILE:"

Con --out la risposta va nel file e a schermo compare solo un riepilogo
(file trovati, motivo di fine, token usati). Senza --out la risposta viene stampata.

Server (in ordine di priorità): --host, variabile QWEN_HOST, 127.0.0.1:8888.
Formati accettati: 192.168.1.50:8888, 192.168.1.50 (porta 8888), [::1]:8888, ::1,
http(s)://host[:porta][/v1].
I valori di --param / --load-param sono letti come JSON se possibile (42, true, "x", [1,2]),
altrimenti come stringa.
"""
import argparse, json, os, re, sys, urllib.error, urllib.request

DEFAULT_HOST = "127.0.0.1:8888"
DEFAULT_PORT = "8888"
KEY_FILE = os.path.expanduser("~/.config/unsloth/api_key")


def read_text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        sys.exit(f"Impossibile leggere {path}: {e.strerror}")


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def base_url(host):
    host = (host or os.environ.get("QWEN_HOST") or DEFAULT_HOST).strip().rstrip("/")
    if re.match(r"^https?://", host):
        url = host  # URL completo: si usa così com'è (porta inclusa o quella standard)
    else:
        hostport, sep, rest = host.partition("/")
        if hostport.count(":") > 1 and not hostport.startswith("["):
            hostport = f"[{hostport}]"  # IPv6 senza parentesi: non può contenere la porta
        if ":" not in hostport.split("]")[-1]:
            hostport += ":" + DEFAULT_PORT
        url = "http://" + hostport + sep + rest
    return url if url.endswith("/v1") else url + "/v1"


def api_key():
    key = os.environ.get("QWEN_API_KEY", "").strip()
    if not key:
        try:
            with open(KEY_FILE, encoding="utf-8") as f:
                key = f.read().strip()
        except FileNotFoundError:
            sys.exit(f"Chiave API non trovata: crea {KEY_FILE} oppure imposta QWEN_API_KEY")
        except OSError as e:
            sys.exit(f"Impossibile leggere {KEY_FILE}: {e.strerror}")
    if not key:
        sys.exit(f"La chiave API è vuota: controlla {KEY_FILE} o QWEN_API_KEY")
    return key


def call(base, path, body=None, timeout=30):
    headers = {"Authorization": f"Bearer {api_key()}"}
    if body is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=body, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"Errore HTTP {e.code} da {base}{path}: {e.read().decode(errors='replace')[:800]}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        sys.exit(f"Impossibile raggiungere {base}: {getattr(e, 'reason', e)}")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        sys.exit(f"Risposta non JSON da {base}{path}: {raw[:300].decode(errors='replace')}")


def kv_pairs(items):
    out = {}
    for item in items or []:
        if "=" not in item:
            sys.exit(f"Parametro non valido (serve chiave=valore): {item}")
        k, v = item.split("=", 1)
        try:
            out[k.strip()] = json.loads(v)
        except json.JSONDecodeError:
            out[k.strip()] = v
    return out


def models(base):
    return call(base, "/models").get("data", [])


def pick_model(base):
    """Restituisce (id, voce /v1/models) del modello da usare."""
    data = models(base)
    if not data:
        sys.exit("Il server non espone alcun modello")
    wanted = os.environ.get("QWEN_MODEL")
    if wanted:
        return wanted, next((m for m in data if m["id"] == wanted), {})
    chat = [m for m in data if not m.get("task")]  # esclude modelli di immagini/audio
    qwen = [m for m in chat if "qwen" in m["id"].lower()]
    m = (qwen or chat or data)[0]
    return m["id"], m


def strip_thinking(text):
    # I template di Qwen spesso emettono solo il tag di chiusura: si toglie tutto fino all'ultimo.
    if "</think>" in text:
        return text.rsplit("</think>", 1)[1].strip(), False
    if text.lstrip().startswith("<think>"):
        return "", True  # ragionamento mai chiuso: risposta troncata durante il ragionamento
    return text.strip(), False


def ask(base, messages, params):
    body = {"model": pick_model(base)[0], "messages": messages, "stream": False, **params}
    resp = call(base, "/chat/completions", body, timeout=1800)
    try:
        choice = resp["choices"][0]
    except (KeyError, IndexError):
        sys.exit(f"Risposta inattesa dal server: {json.dumps(resp)[:500]}")
    text, cut_in_thinking = strip_thinking(choice.get("message", {}).get("content") or "")
    finish = choice.get("finish_reason")
    if finish == "length":
        where = "durante il ragionamento" if cut_in_thinking else "durante la risposta"
        print(f"ATTENZIONE: risposta troncata {where} (max_tokens o contesto esaurito). "
              "L'ultimo file può mancare o essere incompleto: alza --max-tokens o dividi il compito.",
              file=sys.stderr)
    return text, finish, resp.get("usage") or {}


def check(base):
    print(f"Server: {base}")
    for m in models(base):
        print(f"  {m['id']}  loaded={m.get('loaded')}  context={m.get('context_length', '-')}")
    print(f"Modello che verrà usato: {pick_model(base)[0]}")


STATUS_KEYS = ["active_model", "gguf_variant", "loaded", "context_length", "max_context_length",
               "effective_cache_type_kv", "cache_type_kv", "gpu_memory_mode", "gpu_layers",
               "offloaded_layers", "offload_total_layers", "n_cpu_moe", "parallel_slots",
               "speculative_type", "supports_reasoning", "reasoning_effort_levels",
               "reasoning_effort_default", "reasoning_budget"]


def status(base, full=False):
    st = call(base, "/status")
    if full:
        print(json.dumps(st, indent=1))
        return
    print(f"Server: {base}")
    for k in STATUS_KEYS:
        if k in st:
            print(f"  {k}: {json.dumps(st[k])}")


def load(base, a):
    mid, entry = pick_model(base)
    # Senza force_cancel_active il server rifiuta (409) se ci sono generazioni in corso.
    # require_idle non si usa: risulta "occupato" anche senza generazioni attive.
    body = {"model_path": mid, "use_saved_settings": True, "force_cancel_active": a.force_cancel_active}
    if entry.get("quant"):
        body["gguf_variant"] = entry["quant"]
    if a.ctx is not None:
        body["max_seq_length"] = a.ctx
    if a.kv:
        body["cache_type_kv"] = a.kv
    if a.gpu_layers is not None:
        body["gpu_memory_mode"] = "manual"
        body["gpu_layers"] = a.gpu_layers
    if a.n_parallel is not None:
        body["n_parallel"] = a.n_parallel
    if a.reasoning_budget is not None:
        body["reasoning_budget"] = a.reasoning_budget
    body.update(kv_pairs(a.load_param))
    print(f"Caricamento di {mid} su {base} con: "
          + json.dumps({k: v for k, v in body.items() if k != "model_path"}), file=sys.stderr)
    call(base, "/load", body, timeout=1800)
    print("Caricamento completato.", file=sys.stderr)
    status(base)


HEADER = re.compile(r"^#{2,4}\s*FILE:\s*(.+?)\s*$")
OPEN_FENCE = re.compile(r"^(`{3,}|~{3,})[^`]*$")


def clean_path(raw):
    # Qwen a volte scrive il percorso come `src/a.php`, **src/a.php** o "src/a.php".
    return raw.strip().strip("`*\"'").strip()


def parse_blocks(md):
    """Restituisce [(percorso, contenuto)] dai blocchi '### FILE: percorso' + recinto di codice.

    Il blocco si chiude sull'ULTIMA riga di sola chiusura (stesso carattere, lunghezza >= apertura)
    prima dell'intestazione successiva: così i file che contengono a loro volta blocchi di codice
    (README, documentazione) restano interi.
    """
    lines = md.splitlines()
    heads = [i for i, l in enumerate(lines) if HEADER.match(l)]
    blocks, errors = [], []
    for n, h in enumerate(heads):
        path = clean_path(HEADER.match(lines[h]).group(1))
        end = heads[n + 1] if n + 1 < len(heads) else len(lines)
        start = next((i for i in range(h + 1, end) if lines[i].strip()), None)
        m = OPEN_FENCE.match(lines[start]) if start is not None else None
        if not m:
            errors.append(f"{path}: manca il blocco di codice dopo l'intestazione")
            continue
        fence = m.group(1)
        close = re.compile(rf"^{re.escape(fence[0])}{{{len(fence)},}}\s*$")
        closes = [i for i in range(start + 1, end) if close.match(lines[i])]
        if not closes:
            errors.append(f"{path}: blocco di codice non chiuso (risposta troncata?)")
            continue
        blocks.append((path, "\n".join(lines[start + 1:closes[-1]])))
    return blocks, errors


def extract(md, dest, dry_run=False):
    blocks, errors = parse_blocks(md)
    if not blocks and not errors:
        sys.exit("Nessun blocco '### FILE:' trovato nella risposta")
    targets = []
    for path, code in blocks:
        full = os.path.normpath(os.path.join(dest, path))
        if os.path.isabs(path) or os.path.commonpath([full, dest]) != dest:
            errors.append(f"{path}: percorso fuori dalla cartella di destinazione")
        else:
            targets.append((full, code))
    if errors:  # si controlla tutto prima di scrivere: niente scritture a metà
        sys.exit("Nessun file scritto. Problemi:\n  " + "\n  ".join(errors))
    for full, code in targets:
        if dry_run:
            print(f"{'sovrascriverebbe' if os.path.exists(full) else 'creerebbe'} {full}"
                  f" ({code.count(chr(10)) + 1} righe)")
            continue
        os.makedirs(os.path.dirname(full) or ".", exist_ok=True)
        write_text(full, code + "\n")
        print("scritto", full)


def attach(path):
    content = read_text(path)
    longest = max((len(m) for m in re.findall(r"`{3,}", content)), default=0)
    fence = "`" * max(3, longest + 1)  # recinto più lungo di quelli già nel file
    return f"\n\n### FILE ESISTENTE: {path}\n{fence}\n{content}\n{fence}"


def request_params(a):
    p = {"temperature": a.temperature, "max_tokens": a.max_tokens}
    for name in ("top_p", "top_k", "min_p", "repetition_penalty", "seed", "reasoning_effort"):
        if getattr(a, name) is not None:
            p[name] = getattr(a, name)
    if a.stop:
        p["stop"] = a.stop
    if a.thinking is not None:
        p["enable_thinking"] = a.thinking
    if a.json:
        p["response_format"] = {"type": "json_object"}
    p.update(kv_pairs(a.param))
    return p


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--host", help="IP:PORTA o URL di Unsloth Studio (default: QWEN_HOST o 127.0.0.1:8888)")
    mode = p.add_argument_group("azioni")
    mode.add_argument("--check", action="store_true", help="verifica connessione e modelli disponibili")
    mode.add_argument("--status", action="store_true", help="impostazioni del modello caricato")
    mode.add_argument("--status-full", action="store_true", help="come --status ma con tutti i campi")
    mode.add_argument("--load", action="store_true", help="ricarica il modello con nuove impostazioni")
    mode.add_argument("--extract", metavar="RISPOSTA.md", help="scrive i file dai blocchi '### FILE:'")
    mode.add_argument("--dest", default=".", help="cartella di destinazione per --extract")
    mode.add_argument("--dry-run", action="store_true", help="con --extract: elenca senza scrivere")

    g = p.add_argument_group("richiesta")
    g.add_argument("--prompt-file"); g.add_argument("--system-file")
    g.add_argument("--files", nargs="*", default=[]); g.add_argument("--out")
    g.add_argument("--temperature", type=float, default=0.2)
    g.add_argument("--top-p", type=float); g.add_argument("--top-k", type=int)
    g.add_argument("--min-p", type=float); g.add_argument("--repetition-penalty", type=float)
    g.add_argument("--max-tokens", type=int, default=16000)
    g.add_argument("--seed", type=int)
    g.add_argument("--stop", nargs="+")
    t = g.add_mutually_exclusive_group()
    t.add_argument("--no-thinking", dest="thinking", action="store_false", default=None,
                   help="disattiva il ragionamento (più veloce)")
    t.add_argument("--thinking", dest="thinking", action="store_true", help="attiva il ragionamento")
    g.add_argument("--reasoning-effort", help="livello di ragionamento (vedi --status: reasoning_effort_levels)")
    g.add_argument("--json", action="store_true", help="obbliga una risposta JSON")
    g.add_argument("--param", action="append", metavar="CHIAVE=VALORE",
                   help="qualsiasi altro parametro di /v1/chat/completions (ripetibile)")

    l = p.add_argument_group("caricamento (--load)")
    l.add_argument("--ctx", type=int, help="contesto in token (max_seq_length)")
    l.add_argument("--kv", help="tipo della KV cache, es. f16, q8_0, q4_0")
    l.add_argument("--gpu-layers", type=int, help="layer su GPU (attiva la modalità manuale)")
    l.add_argument("--n-parallel", type=int, help="richieste gestite in parallelo")
    l.add_argument("--reasoning-budget", type=int, help="limite di token di ragionamento (-1 = nessuno)")
    l.add_argument("--load-param", action="append", metavar="CHIAVE=VALORE",
                   help="qualsiasi altro parametro di /v1/load (ripetibile)")
    l.add_argument("--force-cancel-active", action="store_true",
                   help="interrompe le generazioni in corso invece di rifiutare il caricamento")
    a = p.parse_args()

    if a.extract:
        extract(read_text(a.extract), os.path.abspath(a.dest), a.dry_run); sys.exit()
    base = base_url(a.host)
    if a.check:
        check(base); sys.exit()
    if a.status or a.status_full:
        status(base, a.status_full); sys.exit()
    if a.load:
        load(base, a); sys.exit()
    if not a.prompt_file:
        p.error("serve --prompt-file (oppure --check / --status / --load / --extract)")
    msgs = []
    if a.system_file:
        msgs.append({"role": "system", "content": read_text(a.system_file)})
    user = read_text(a.prompt_file) + "".join(attach(f) for f in a.files)
    msgs.append({"role": "user", "content": user})
    out, finish, usage = ask(base, msgs, request_params(a))
    if not a.out:
        print(out)
        sys.exit()
    write_text(a.out, out + "\n")
    blocks, errors = parse_blocks(out)
    print(f"Risposta salvata in {a.out}  (fine: {finish}, token prompt/risposta: "
          f"{usage.get('prompt_tokens', '?')}/{usage.get('completion_tokens', '?')})")
    for path, code in blocks:
        print(f"  FILE {path}  ({code.count(chr(10)) + 1} righe)")
    for e in errors:
        print(f"  PROBLEMA {e}")
    if not blocks and not errors:
        print("  nessun blocco '### FILE:' (risposta solo testo)")
