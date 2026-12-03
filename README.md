# SetupSmart Italia

Comparatore tech statico in italiano: laptop, desktop, monitor e periferiche in un catalogo JSON, ricerca/filtri nel browser e confronto fino a tre prodotti. Non richiede database, Node.js, build o librerie Python esterne. L'interfaccia usa Tailwind CSS via CDN; per caricare i dati occorre una connessione internet e un server HTTP statico.

## Avvio locale

```bash
python3 -m http.server 8000
```

Apri `http://localhost:8000`. Non aprire `index.html` come file: il browser deve poter caricare i JSON con `fetch`.

## Catalogo

- `data/curated.json`: prodotti e configurazioni selezionati; include 21 laptop, 12 desktop, 14 monitor e 11 periferiche.
- `data/live_ebay.json`: snapshot di annunci a prezzo fisso restituiti dalla Browse API eBay. Inizialmente è vuoto.
- `data/status.json`: timestamp e contatori mostrati nell'interfaccia.
- `assets/*.svg`: illustrazioni locali per categoria, senza dipendenze da immagini remote.

I prezzi `indicativo` sono stime editoriali, non quotazioni in tempo reale. I punteggi sono indicativi e non rappresentano test di laboratorio. Le ricerche Amazon usano il nome esatto del modello e il tag segnaposto `TUOTAG-21`: non sono stati inventati ASIN. Verifica SKU, varianti, prezzo e disponibilità prima di pubblicare o acquistare.

## Aggiornamento eBay

Esegui manualmente la validazione del catalogo:

```bash
python3 scripts/update_catalog.py
```

Senza credenziali lo script valida `curated.json`, conserva gli annunci live già salvati e aggiorna `status.json`. Per interrogare la Browse API imposta i tre segreti GitHub Actions `EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET` e `EBAY_CAMPID`. Lo script richiede un token OAuth client-credentials, usa il marketplace `EBAY_IT` e rimpiazza la cache con gli annunci a prezzo fisso ancora attivi. Gli errori API o di schema fanno fallire esplicitamente l'esecuzione senza cancellare la cache precedente.

Il workflow `.github/workflows/update-catalog.yml` parte ogni due ore al minuto 17 o manualmente, valida/aggiorna i JSON e committa su `main` solo se i file JSON sono cambiati. Richiede `contents: write` e il permesso del repository per GitHub Actions di creare commit.

## Affiliazioni e trasparenza

Prima della pubblicazione sostituisci `TUOTAG-21` con il tag Amazon approvato. Le ricerche eBay includono `mkrid=724-53478-19255-0` e il segnaposto `TUOCAMPID`: configura il tuo campaign ID per l'affiliazione EPN. I link Subito sono ricerche esterne non affiliate. Il footer contiene le informative Amazon, eBay Partner Network e Subito.it.
