from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
import requests
import csv
import io
import time
from bs4 import BeautifulSoup

app = Flask(__name__)
app.secret_key = 'super_secret_key_per_i_flash_messages'

# ==========================================
# 1. INIZIALIZZAZIONE DATABASE & CONNESSIONI
# ==========================================

def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS collezione (
            id TEXT PRIMARY KEY,
            nome TEXT,
            set_code TEXT,
            rarita TEXT,
            immagine_url TEXT,
            quantita INTEGER DEFAULT 1,
            prezzo_acquisto REAL,
            prezzo_attuale REAL,
            colori TEXT,       
            tipo TEXT          
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS meta_archetipi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_mazzo TEXT UNIQUE,
            formato TEXT,
            win_rate REAL,
            diffusione REAL
        )
    ''')

    conn.commit()
    conn.close()

# Forziamo la creazione della tabella all'avvio dello script
init_db()

def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

# ROZZA VISUALIZZAZIONE DASHBOARD METAGAME
# ROZZA VISUALIZZAZIONE DASHBOARD METAGAME CON MATCHUP AUTOMATICI
# ROZZA VISUALIZZAZIONE DASHBOARD METAGAME CON FORMATO CORRETTO
@app.route('/meta')
def meta_analyzer():
    conn = get_db_connection()
    
    # Recuperiamo tutti i mazzi del meta dal DB ordinati per forza
    archetipi = conn.execute('SELECT * FROM meta_archetipi ORDER BY win_rate DESC').fetchall()
    
    elenco_mazzi = [dict(m) for m in archetipi]
    analisi_mazzi = []
    
    for mazzo_corrente in elenco_mazzi:
        nome_m = mazzo_corrente['nome_mazzo']
        wr_m = mazzo_corrente['win_rate']
        formato_m = mazzo_corrente['formato'] # <-- Estraiamo il formato dal DB!
        
        favorevoli = []
        sfavorevoli = []
        
        # Algoritmo di incrocio per i matchup
        for sfidante in elenco_mazzi:
            if sfidante['nome_mazzo'] == nome_m:
                continue
                
            wr_sfidante = sfidante['win_rate']
            diff_potenziale = wr_m - wr_sfidante
            
            if diff_potenziale >= 1.5:
                favorevoli.append(sfidante['nome_mazzo'])
            elif diff_potenziale <= -1.5:
                sfavorevoli.append(sfidante['nome_mazzo'])
                
        # Inseriamo tutti i dati nel dizionario finale, formato incluso!
        analisi_mazzi.append({
            'nome': nome_m,
            'win_rate': wr_m,
            'formato': formato_m,
            'diffusione': mazzo_corrente['diffusione'],
            'partite': mazzo_corrente['partite'] if 'partite' in mazzo_corrente.keys() else 0, # <-- Aggiungi questo!
            'matchups_ok': favorevoli[:4],
            'matchups_ko': sfavorevoli[:4]
        })
        
    conn.close()
    return render_template('meta.html', mazzi=analisi_mazzi)

@app.route('/importa_meta_live')
def importa_meta_live():
    url = "https://mtgdecks.net/Pauper/winrates/range:last60days"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7"
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=15)
        if response.status_code != 200:
            flash(f"Impossibile connettersi a MTGDecks. Stato: {response.status_code}", "danger")
            return redirect(url_for('meta_analyzer'))
            
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Cerchiamo direttamente tutte le righe con classe "item" che contengono l'attributo "data-name"
        righe = soup.find_all('tr', class_='item')
        print(f"🔍 [SCRAPER] Righe della griglia individuate: {len(righe)}")
        
        conn = get_db_connection()
        conn.execute('DELETE FROM meta_archetipi')
        
        mazzi_inseriti = 0
        
        for riga in righe:
            # Estraiamo i dati direttamente dagli attributi dell'HTML!
            nome_mazzo = riga.get('data-name')
            winrate_raw = riga.get('data-winrate')
            matches_raw = riga.get('data-matches')
            
            # Se manca il nome o la winrate, saltiamo la riga per sicurezza
            if not nome_mazzo or not winrate_raw:
                continue
                
            try:
                # Convertiamo la winrate (es. 0.54116) in percentuale leggibile (54.1)
                win_rate = round(float(winrate_raw) * 100, 1)
                
                # Convertiamo il numero di match per calcolare la diffusione
                partite = int(matches_raw) if matches_raw else 0
                # Calcoliamo una percentuale di diffusione indicativa basata sul volume di partite
                diffusione = round((partite / 15000) * 100, 1) if partite > 0 else 2.0
                
            except ValueError:
                # Se c'è un errore di conversione numerica, saltiamo la riga
                continue 
            
            # Salviamo nel database locale
            if win_rate > 0:
                    print(f"💾 [DATABASE] Inserisco: {nome_mazzo} | WR: {win_rate}% | Partite: {partite}")
                    conn.execute('''
                        INSERT OR REPLACE INTO meta_archetipi (nome_mazzo, formato, win_rate, diffusione, partite)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (nome_mazzo, "Pauper", win_rate, diffusione, partite))
                    mazzi_inseriti += 1
        
        conn.commit()
        conn.close()
        
        if mazzi_inseriti > 0:
            flash(f"Analisi completata! Sincronizzati {mazzi_inseriti} archetipi dal Meta Live.", "success")
        else:
            flash("Nessun mazzo estratto. Controlla la classe della tabella.", "warning")
            
    except Exception as e:
        print(f"❌ [CRASH SCRAPER]: {e}")
        flash(f"Errore durante lo scraping: {e}", "danger")
        
    return redirect(url_for('meta_analyzer'))

# ==========================================
# 2. FUNZIONI HELPER / CORE API
# ==========================================

def aggiorna_dati_scryfall_bulk():
    """Aggiorna i prezzi e i dati strutturali a gruppi di 75 carte per massima efficienza"""
    conn = get_db_connection()
    carte = conn.execute('SELECT id FROM collezione').fetchall()
    
    if not carte:
        conn.close()
        return

    ids = [c['id'] for c in carte]
    headers = {
        "User-Agent": "PyMTGCollectionApp/1.0 (francis@project.local)",
        "Content-Type": "application/json"
    }
    
    for i in range(0, len(ids), 75):
        chunk = ids[i:i+75]
        chunk_json = {"identifiers": [{"id": cid} for cid in chunk]}
        
        try:
            response = requests.post("https://api.scryfall.com/cards/collection", headers=headers, json=chunk_json)
            if response.status_code == 200:
                risultati = response.json().get('data', [])
                
                conn_write = get_db_connection()
                for card_data in risultati:
                    cid = card_data.get('id')
                    prezzo = card_data.get('prices', {}).get('eur') or card_data.get('prices', {}).get('usd') or 0.0
                    
                    colori_list = card_data.get('colors')
                    if colori_list is None and 'card_faces' in card_data:
                        colori_list = card_data['card_faces'][0].get('colors', [])
                    colori_str = ",".join(colori_list) if colori_list else "C"
                    
                    type_line = card_data.get('type_line', '')
                    tipo = type_line.split("—")[0].strip().split(" ")[0] if type_line else "Unknown"

                    conn_write.execute('''
                        UPDATE collezione 
                        SET prezzo_attuale = ?, colori = ?, tipo = ?
                        WHERE id = ?
                    ''', (float(prezzo), colori_str, tipo, cid))
                conn_write.commit()
                conn_write.close()
        except Exception as e:
            print(f"Errore nell'aggiornamento bulk: {e}")
            
        time.sleep(0.1)
    conn.close()


# ==========================================
# 3. ROTTE DELL'APPLICAZIONE FLASK
# ==========================================

# Homepage con filtri e statistiche
@app.route('/')
def index():
    filtro_colore = request.args.get('colore', '').strip()
    filtro_tipo = request.args.get('tipo', '').strip()
    filtro_rarita = request.args.get('rarita', '').strip()

    conn = get_db_connection()
    
    query = "SELECT * FROM collezione WHERE 1=1"
    params = []
    
    if filtro_colore:
        query += " AND colori LIKE ?"
        params.append(f"%{filtro_colore}%")
    if filtro_tipo:
        query += " AND tipo LIKE ?"
        params.append(f"%{filtro_tipo}%")
    if filtro_rarita:
        query += " AND rarita LIKE ?"
        params.append(f"%{filtro_rarita}%")
        
    carte = conn.execute(query, params).fetchall()
    tutte_le_carte = conn.execute('SELECT quantita, prezzo_acquisto, prezzo_attuale, colori FROM collezione').fetchall()
    
    valore_totale_acquisto = 0
    valore_totale_attuale = 0
    conteggio_colori = {"W": 0, "U": 0, "B": 0, "R": 0, "G": 0, "C": 0}
    
    for c in tutte_le_carte:
        qta = c['quantita']
        valore_totale_acquisto += (c['prezzo_acquisto'] or 0) * qta
        valore_totale_attuale += (c['prezzo_attuale'] or 0) * qta
        
        if c['colori']:
            for col in c['colori'].split(','):
                col_clean = col.strip().upper()
                if col_clean in conteggio_colori:
                    conteggio_colori[col_clean] += qta

    conn.close()

    tipi_disponibili = ["Creature", "Instant", "Sorcery", "Enchantment", "Artifact", "Planeswalker", "Land"]
    rarita_disponibili = ["Common", "Uncommon", "Rare", "Mythic"]

    return render_template('index.html', 
                           collezione=carte, 
                           val_acquisto=round(valore_totale_acquisto, 2),
                           val_attuale=round(valore_totale_attuale, 2),
                           stat_colori=conteggio_colori,
                           tipi=tipi_disponibili,
                           rarita_list=rarita_disponibili,
                           filtri={'colore': filtro_colore, 'tipo': filtro_tipo, 'rarita': filtro_rarita},
                           risultati_ricerca=None)


# API asincrona per l'importazione riga per riga con barra di avanzamento
@app.route('/importa_singola_api', methods=['POST'])
def importa_singola_api():
    dati_riga = request.json
    if not dati_riga:
        return {"status": "error", "message": "Dati mancanti"}, 400

    scryfall_id = dati_riga.get('Scryfall ID', '').strip().replace('"', '')
    nome = dati_riga.get('Name')
    set_code = dati_riga.get('Set code')
    rarita = dati_riga.get('Rarity')
    quantita_str = dati_riga.get('Quantity')
    prezzo_acq_str = dati_riga.get('Purchase price')

    if not scryfall_id or not nome:
        return {"status": "skipped", "message": "Riga incompleta"}, 200

    try:
        quantita = int(quantita_str) if quantita_str else 1
    except ValueError:
        quantita = 1

    try:
        prezzo_acquisto = float(prezzo_acq_str) if prezzo_acq_str else 0.0
    except ValueError:
        prezzo_acquisto = 0.0

    colori_str = "C"
    tipo_principale = "Unknown"
    prezzo_attuale = 0.0
    
    headers = {
        "User-Agent": "PyMTGCollectionApp/1.0 (francis@project.local)",
        "Accept": "application/json"
    }
    
    try:
        url_api = f"https://api.scryfall.com/cards/{scryfall_id}"
        response = requests.get(url_api, headers=headers, timeout=5)
        time.sleep(0.08) 
        
        if response.status_code == 200:
            dati_carta = response.json()
            prezzo_attuale = dati_carta.get('prices', {}).get('eur') or dati_carta.get('prices', {}).get('usd') or 0.0
            
            colori_list = dati_carta.get('colors')
            if colori_list is None and 'card_faces' in dati_carta:
                colori_list = dati_carta['card_faces'][0].get('colors', [])
            colori_str = ",".join(colori_list) if colori_list else "C"
            
            type_line = dati_carta.get('type_line', '')
            if type_line:
                tipo_principale = type_line.split("—")[0].strip().split(" ")[0]
    except Exception as e:
        print(f"Errore Scryfall per {nome}: {e}")

    c1, c2 = scryfall_id[0], scryfall_id[1]
    immagine_url = f"https://cards.scryfall.io/normal/front/{c1}/{c2}/{scryfall_id}.jpg"
    rarita_formattata = rarita.capitalize() if rarita else "Unknown"
    set_formattato = set_code.upper() if set_code else "???"

    conn = get_db_connection()
    carta_esistente = conn.execute('SELECT quantita FROM collezione WHERE id = ?', (scryfall_id,)).fetchone()
    
    if carta_esistente:
        nuova_qta = carta_esistente['quantita'] + quantita
        conn.execute('UPDATE collezione SET quantita = ? WHERE id = ?', (nuova_qta, scryfall_id))
    else:
        conn.execute('''
            INSERT INTO collezione (id, nome, set_code, rarita, immagine_url, quantita, prezzo_acquisto, prezzo_attuale, colori, tipo) 
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (scryfall_id, nome, set_formattato, rarita_formattata, immagine_url, quantita, prezzo_acquisto, float(prezzo_attuale), colori_str, tipo_principale))
    
    conn.commit()
    conn.close()

    return {"status": "success", "card": nome}, 200


# Ricerca manuale singola carta
@app.route('/cerca', methods=['POST'])
def cerca_carta():
    nome_carta = request.form.get('nome_carta', '').strip()
    if not nome_carta:
        return redirect(url_for('index'))
        
    headers = {
        "User-Agent": "PyMTGCollectionApp/1.0 (francis@project.local)",
        "Accept": "application/json"
    }
    
    url = f"https://api.scryfall.com/cards/named?fuzzy={nome_carta}"
    risultati = None
    
    try:
        response = requests.get(url, headers=headers, timeout=5)
        if response.status_code == 200:
            dati = response.json()
            card_id = dati['id']
            
            if 'image_uris' in dati:
                img = dati['image_uris']['normal']
            elif 'card_faces' in dati and 'image_uris' in dati['card_faces'][0]:
                img = dati['card_faces'][0]['image_uris']['normal']
            else:
                img = f"https://cards.scryfall.io/normal/front/{card_id[0]}/{card_id[1]}/{card_id}.jpg"
            
            risultati = {
                'id': card_id,
                'nome': dati['name'],
                'set_code': dati['set'].upper(),
                'rarita': dati['rarity'].capitalize(),
                'immagine_url': img
            }
        else:
            flash(f'Carta "{nome_carta}" non trovata su Scryfall.', 'danger')
    except Exception as e:
        print(f"Errore nella ricerca della carta: {e}")
        flash('Errore di connessione durante la ricerca.', 'danger')

    conn = get_db_connection()
    carte = conn.execute("SELECT * FROM collezione").fetchall()
    tutte_le_carte = conn.execute('SELECT quantita, prezzo_acquisto, prezzo_attuale, colori FROM collezione').fetchall()
    
    valore_totale_acquisto = 0
    valore_totale_attuale = 0
    conteggio_colori = {"W": 0, "U": 0, "B": 0, "R": 0, "G": 0, "C": 0}
    
    for c in tutte_le_carte:
        qta = c['quantita']
        valore_totale_acquisto += (c['prezzo_acquisto'] or 0) * qta
        valore_totale_attuale += (c['prezzo_attuale'] or 0) * qta
        if c['colori']:
            for col in c['colori'].split(','):
                col_clean = col.strip().upper()
                if col_clean in conteggio_colori: conteggio_colori[col_clean] += qta
    conn.close()

    tipi_disponibili = ["Creature", "Instant", "Sorcery", "Enchantment", "Artifact", "Planeswalker", "Land"]
    rarita_disponibili = ["Common", "Uncommon", "Rare", "Mythic"]

    return render_template('index.html', 
                           collezione=carte, 
                           risultati_ricerca=risultati, 
                           val_acquisto=round(valore_totale_acquisto, 2),
                           val_attuale=round(valore_totale_attuale, 2),
                           stat_colori=conteggio_colori,
                           tipi=tipi_disponibili,
                           rarita_list=rarita_disponibili,
                           filtri={'colore': '', 'tipo': '', 'rarita': ''})


# Aggiunta manuale post-ricerca
@app.route('/aggiungi', methods=['POST'])
def aggiungi_carta_manuale():
    card_id = request.form['id']
    nome = request.form['nome']
    set_code = request.form['set_code']
    rarita = request.form['rarita']
    immagine_url = request.form['immagine_url']
    
    conn = get_db_connection()
    carta_esistente = conn.execute('SELECT quantita FROM collezione WHERE id = ?', (card_id,)).fetchone()
    
    if carta_esistente:
        conn.execute('UPDATE collezione SET quantita = ? WHERE id = ?', (carta_esistente['quantita'] + 1, card_id))
    else:
        colori_str = "C"
        tipo_principale = "Unknown"
        prezzo_attuale = 0.0
        
        headers = {"User-Agent": "PyMTGCollectionApp/1.0 (francis@project.local)"}
        try:
            response = requests.get(f"https://api.scryfall.com/cards/{card_id}", headers=headers, timeout=5)
            if response.status_code == 200:
                dati_carta = response.json()
                prezzo_attuale = dati_carta.get('prices', {}).get('eur') or dati_carta.get('prices', {}).get('usd') or 0.0
                
                colori_list = dati_carta.get('colors')
                if colori_list is None and 'card_faces' in dati_carta:
                    colori_list = dati_carta['card_faces'][0].get('colors', [])
                colori_str = ",".join(colori_list) if colori_list else "C"
                
                type_line = dati_carta.get('type_line', '')
                if type_line:
                    tipo_principale = type_line.split("—")[0].strip().split(" ")[0]
        except Exception as e:
            print(f"Errore recupero dati carta singola: {e}")

        conn.execute('''
            INSERT INTO collezione (id, nome, set_code, rarita, immagine_url, quantita, prezzo_acquisto, prezzo_attuale, colori, tipo) 
            VALUES (?, ?, ?, ?, ?, 1, 0.0, ?, ?, ?)
        ''', (card_id, nome, set_code, rarita, immagine_url, float(prezzo_attuale), colori_str, tipo_principale))
        
    conn.commit()
    conn.close()
    
    flash(f'Carta "{nome}" aggiunta con successo!', 'success')
    return redirect(url_for('index'))


# Pulsante "+" nella griglia
@app.route('/incrementa/<string:card_id>')
def incrementa_carta(card_id):
    conn = get_db_connection()
    conn.execute('UPDATE collezione SET quantita = quantita + 1 WHERE id = ?', (card_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('index'))


# Pulsante "-" nella griglia
@app.route('/decrementa/<string:card_id>')
def decrementa_carta(card_id):
    conn = get_db_connection()
    carta = conn.execute('SELECT quantita FROM collezione WHERE id = ?', (card_id,)).fetchone()
    
    if carta:
        if carta['quantita'] > 1:
            conn.execute('UPDATE collezione SET quantita = quantita - 1 WHERE id = ?', (card_id,))
        else:
            conn.execute('DELETE FROM collezione WHERE id = ?', (card_id,))
            
    conn.commit()
    conn.close()
    return redirect(url_for('index'))


# Aggiornamento manuale prezzi live
@app.route('/aggiorna_prezzi')
def aggiorna_prezzi():
    aggiorna_dati_scryfall_bulk()
    flash('Prezzi e dati aggiornati con successo da Scryfall!', 'success')
    return redirect(url_for('index'))

# ==========================================
# 5. STRUMENTO VERIFICA LISTE (DECK CHECK)
# ==========================================

@app.route('/verifica', methods=['GET', 'POST'])
def verifica_lista():
    carte_mancanti = []
    carte_presenti = []
    testo_inserito = ""
    mostra_risultati = False

    if request.method == 'POST':
        testo_inserito = request.form.get('lista_carte', '')
        mostra_risultati = True
        
        # Connessione al DB per estrarre tutti i nomi in minuscolo per un confronto sicuro
        conn = get_db_connection()
        collezione_db = conn.execute('SELECT nome, quantita FROM collezione').fetchall()
        # Creiamo un dizionario {nome_carta_lower: quantita}
        dizionario_collezione = {c['nome'].lower().strip(): c['quantita'] for c in collezione_db}
        conn.close()

        # Elaboriamo il testo della textbox riga per riga
        for riga in testo_inserito.split('\n'):
            riga = riga.strip()
            if not riga:
                continue

            # Gestiamo il formato classico delle liste (es. "4 Lightning Bolt" oppure "1 Black Lotus")
            parti = riga.split(' ', 1)
            quantita_richiesta = 1
            nome_carta = riga

            if parti[0].isdigit():
                quantita_richiesta = int(parti[0])
                nome_carta = parti[1].strip()

            # Puliamo il nome da eventuali virgolette
            nome_carta_pulito = nome_carta.replace('"', '').strip()
            nome_lower = nome_carta_pulito.lower()

            # Confronto con la collezione
            if nome_lower in dizionario_collezione:
                qta_posseduta = dizionario_collezione[nome_lower]
                if qta_posseduta >= quantita_richiesta:
                    carte_presenti.append({
                        'nome': nome_carta_pulito,
                        'richiesta': quantita_richiesta,
                        'posseduta': qta_posseduta,
                        'status': 'Completo'
                    })
                else:
                    carte_mancanti.append({
                        'nome': nome_carta_pulito,
                        'richiesta': quantita_richiesta,
                        'posseduta': qta_posseduta,
                        'mancanti': quantita_richiesta - qta_posseduta,
                        'status': 'Parziale'
                    })
            else:
                carte_mancanti.append({
                    'nome': nome_carta_pulito,
                    'richiesta': quantita_richiesta,
                    'posseduta': 0,
                    'mancanti': quantita_richiesta,
                    'status': 'Mancante'
                })

    return render_template('verifica.html', 
                           mostra_risultati=mostra_risultati,
                           carte_mancanti=carte_mancanti,
                           carte_presenti=carte_presenti,
                           testo_inserito=testo_inserito)

# ==========================================
# 4. AVVIO DEL SERVER FLASK
# ==========================================
if __name__ == '__main__':
    app.run(debug=True)