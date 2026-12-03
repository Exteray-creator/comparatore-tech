# SetupSmart Italia

Comparatore tech italiano statico e leggero: 58 schede curate per laptop, desktop, monitor e periferiche, filtri nel browser e confronto fino a tre prodotti. Non richiede database, Node.js, build o librerie Python esterne. Le pagine e i dati possono essere serviti da qualunque hosting statico; Tailwind CSS viene caricato dal CDN.

## Avvio locale

```bash
python3 -m http.server 8000
```

Apri `http://localhost:8000`. Usa un server HTTP perché il browser carica i cataloghi JSON con `fetch`.

## Struttura

- `index.html`: catalogo, ricerca, filtri e comparatore.
- `data/curated.json`: modelli/configurazioni selezionati; 21 laptop, 12 desktop, 14 monitor e 11 periferiche.
- `data/live_ebay.json`: snapshot degli annunci eBay restituiti dalla Browse API; può essere vuoto se mancano le credenziali.
- `data/status.json`: contatori e data mostrati nell'interfaccia.
- `scripts/update_catalog.py`: validazione e aggiornamento della cache eBay in Python standard.
- `.github/workflows/update-catalog.yml`: esecuzione schedulata ogni due ore e manuale.
- `privacy.html`, `cookie.html`, `chi-siamo.html`: informative e dettagli editoriali.
- `assets/`: illustrazioni SVG locali, stile condiviso e preferenze cookie.

I link agli store sono ricerche dirette e pulite, senza parametri di affiliazione. Il progetto non riceve commissioni da Amazon, eBay o Subito. Gli spazi banner sono segnaposto: non viene caricato codice pubblicitario o AdSense.

Prezzi e punteggi curati sono indicativi, non quotazioni o test di laboratorio. Le specifiche possono dipendere dalla variante/SKU; verifica modello, prezzo, venditore, condizione e disponibilità prima dell'acquisto. Gli annunci eBay vengono etichettati come live e la loro cache non viene cancellata se una richiesta API fallisce.

## Aggiornamento eBay

Valida il catalogo e aggiorna i contatori localmente:

```bash
python3 scripts/update_catalog.py
```

Per abilitare l'aggiornamento automatico, configura in GitHub Actions solo i segreti `EBAY_CLIENT_ID` e `EBAY_CLIENT_SECRET`. Lo script usa OAuth client-credentials, il marketplace `EBAY_IT` e la Browse API. Senza credenziali valida i JSON, mantiene la cache esistente e aggiorna `status.json`. Errori API o di schema fanno fallire esplicitamente il job. Il workflow committa su `main` soltanto quando cambiano i JSON e richiede `contents: write`.

## Pubblicità e pubblicazione

Gli slot in pagina non caricano annunci. Prima di attivare Google AdSense, il gestore deve completare l'identità e il contatto del titolare nelle informative, descrivere i servizi realmente usati e integrare una CMP certificata Google compatibile con i requisiti applicabili in SEE/Regno Unito/Svizzera. Il banner locale di preferenze non sostituisce una CMP certificata.
