# 🃏 Gestore Collezione MTG Pro & Meta Analyzer

Un'applicazione web leggera e reattiva sviluppata in **Python (Flask)** e **Tailwind CSS** per tracciare la tua collezione di Magic: The Gathering, verificare le liste dei mazzi al volo e analizzare il metagame competitivo (Pauper) con dati in tempo reale.

---

## ✨ Funzionalità Principali

* **📈 Dashboard Economica:** Calcolo istantaneo del valore stimato della collezione e confronto con la spesa storica d'acquisto.
* **📊 Grafico di Distribuzione:** Grafico a torta interattivo (Chart.js) per l'analisi del bilanciamento dei colori del mana.
* **⚡ Importazione CSV Asincrona:** Caricamento dei file CSV esportati da *ManaBox* con una barra di avanzamento in tempo reale riga per riga per evitare blocchi delle API.
* **🔍 Ricerca Live e Quantità Rapida:** Filtro istantaneo client-side per nome carta e pulsanti `+` / `-` direttamente sulle card della griglia per aggiornare le quantità al volo.
* **📋 Deck Check (Verifica Liste):** Textbox dedicata in cui incollare le liste dei mazzi per scoprire all'istante quali carte mancano e in quale quantità rispetto alla collezione.
* **📊 Meta Game Analyzer (Pauper Live):** Uno scraper integrato che estrae le Win Rate reali e il volume di match degli ultimi 60 giorni direttamente da *MTGDecks*, generando una matrice predittiva dei Matchup favorevoli e sfavorevoli.

---

## 🛠️ Tecnologie Utilizzate

* **Backend:** Python 3.13+, Flask
* **Database:** SQLite3
* **Frontend:** Tailwind CSS v4, Chart.js
* **Scraping & API:** Requests, BeautifulSoup4 (BS4), Scryfall API

---

## 🚀 Come Iniziare

### 1. Clonazione del progetto e configurazione venv
Apri il terminale nella cartella in cui desideri salvare il progetto:

```bash
git clone [https://github.com/tuo-username/PyMTGCollection.git](https://github.com/tuo-username/PyMTGCollection.git)
cd PyMTGCollection