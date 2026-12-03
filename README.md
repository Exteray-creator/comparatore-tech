# Migliori Setup & Tech Economici

Comparatore statico in italiano, senza database né build: `index.html` mostra il catalogo caricato da `products.json`. La pagina usa Tailwind CSS via CDN e JavaScript vanilla; serve una connessione internet per Tailwind e per aprire i link Amazon.

## Avvio

Apri la cartella del progetto nel terminale e avvia un server statico, per esempio:

```bash
python3 -m http.server 8000
```

Visita `http://localhost:8000`. Non aprire `index.html` direttamente come file: i browser bloccano spesso il caricamento di JSON locale.

## File

- `index.html` — interfaccia responsive, filtri, schede prodotto e confronto rapido.
- `products.json` — catalogo centralizzato con specifiche, pro e contro e prezzi indicativi.

Prima di pubblicare, sostituisci `TUOTAG-21` nei link Amazon con il tuo ID di affiliazione e controlla prezzi, disponibilità e varianti delle offerte. I prezzi nel catalogo sono stime editoriali, possono cambiare e non vengono aggiornati automaticamente. La disclosure del programma Amazon è inclusa nel footer della pagina.
