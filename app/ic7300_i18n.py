"""Shared controller language preference and interface labels."""
import json
import os
from pathlib import Path
import tempfile

from PIL import Image, ImageDraw


LANGUAGES = {"it": "Italiano", "en": "English", "fr": "Français", "de": "Deutsch", "es": "Español"}
FLAGS = {"it": "🇮🇹", "en": "🇬🇧", "fr": "🇫🇷", "de": "🇩🇪", "es": "🇪🇸"}
LANGUAGE_FILE = Path.home() / ".config/ic7300-web/language"
_language = None

# Italian source followed by English, French, German and Spanish.
LABELS = """
ΔS stimato sul rumore · 6 dB per punto S|Estimated ΔS above noise · 6 dB per S unit|ΔS estimé sur le bruit · 6 dB par point S|ΔS über Rauschen, geschätzt · 6 dB je S-Stufe|ΔS estimado sobre el ruido · 6 dB por punto S
Ingrandisci il globo|Zoom in on the globe|Agrandir le globe|Globus vergrößern|Ampliar el globo
Riduci il globo|Zoom out on the globe|Réduire le globe|Globus verkleinern|Reducir el globo
Zoom con la rotellina|Scroll to zoom|Zoom avec la molette|Zoom per Mausrad|Zoom con la rueda
Trascina per ruotare|Drag to rotate|Glisser pour tourner|Zum Drehen ziehen|Arrastra para girar
DXCC indicativo|Approx. DXCC|DXCC estimé|DXCC ungefähr|DXCC aproximado
Centra|Center|Centrer|Zentrieren|Centrar
Chi mi riceve?|Who hears me?|Qui me reçoit ?|Wer hört mich?|¿Quién me recibe?
Mappamondo|Globe|Globe|Globus|Globo
Paese RX|RX country|Pays RX|RX-Land|País RX
Paesi|Countries|Pays|Länder|Países
Tutti gli spot|All spots|Tous les spots|Alle Spots|Todos los spots
Rapporti|Reports|Rapports|Rapporte|Informes
rapporti|reports|rapports|Rapporte|informes
Storico locale|Local history|Historique local|Lokal gespeichert|Historial local
Storico non disponibile|History unavailable|Historique indisponible|Verlauf nicht verfügbar|Historial no disponible
Nessun rapporto locale con questi filtri|No local reports with these filters|Aucun rapport local avec ces filtres|Keine lokalen Rapporte für diese Filter|Sin informes locales con estos filtros
Posizioni indicative per entità DXCC|Approximate positions by DXCC entity|Positions estimées par entité DXCC|Ungefähre Positionen nach DXCC-Gebiet|Posiciones estimadas por entidad DXCC
Rapporti raccolti con RBN attivo|Reports collected while RBN is active|Rapports recueillis avec RBN actif|Rapporte bei aktivem RBN|Informes con RBN activo
Tocca la frequenza per la sintonia|Tap the frequency to tune|Toucher la fréquence pour accorder|Zum Abstimmen Frequenz antippen|Pulsa la frecuencia para sintonizar
Ultimo rapporto per TX|Latest report per TX|Dernier rapport par TX|Letzter Rapport pro TX|Último informe por TX
Imposta il nominativo di stazione|Set the station callsign|Définir l’indicatif de station|Rufzeichen einstellen|Configura el indicativo
tratte|paths|trajets|Pfade|rutas
Dettagli|Details|Détails|Details|Detalles
RBN ufficiale|Official RBN|RBN officiel|Offizielles RBN|RBN oficial
Tutti|All|Tous|Alle|Todos
Filtri|Filters|Filtres|Filter|Filtros
Nessuno spot con questi filtri|No spots with these filters|Aucun spot avec ces filtres|Keine Spots mit diesen Filtern|Sin spots con estos filtros
Spot RBN non disponibili|RBN spots unavailable|Spots RBN indisponibles|RBN-Spots nicht verfügbar|Spots RBN no disponibles
Lingua|Language|Langue|Sprache|Idioma
Sicilia|Sicily|Sicile|Sizilien|Sicilia
Lingua del pannello|Panel language|Langue du panneau|Bedienfeldsprache|Idioma del panel
Apri pannello|Open panel|Ouvrir le panneau|Bedienfeld öffnen|Abrir panel
Calibra touch|Calibrate touch|Calibrer le tactile|Touch kalibrieren|Calibrar pantalla táctil
Calibrazione touch|Touch calibration|Calibrage tactile|Touch-Kalibrierung|Calibración táctil
Tocca il centro della croce con lo stilo.|Tap the crosshair with the stylus.|Touchez la croix avec le stylet.|Kreuz mit dem Stift antippen.|Toca la cruz con el lápiz.
Tocca la croce con lo stilo e rilascia|Tap the crosshair with the stylus and release|Touchez la croix puis relâchez|Kreuz antippen und loslassen|Toca la cruz y suelta el lápiz
Modo|Mode|Mode|Betriebsart|Modo
Selezione banda FT4|FT4 band selection|Sélection de bande FT4|FT4-Bandwahl|Selección de banda FT4
Selezione banda WSPR|WSPR band selection|Sélection de bande WSPR|WSPR-Bandwahl|Selección de banda WSPR
Selezione banda SSTV|SSTV band selection|Sélection de bande SSTV|SSTV-Bandwahl|Selección de banda SSTV
In attesa di un segnale SSTV|Waiting for an SSTV signal|En attente d’un signal SSTV|Warte auf ein SSTV-Signal|Esperando una señal SSTV
beacon ricevuti|beacons received|balises reçues|empfangene Baken|balizas recibidas
Selezione banda RTTY|RTTY band selection|Sélection de bande RTTY|RTTY-Bandwahl|Selección de banda RTTY
Spettro audio RTTY|RTTY audio spectrum|Spectre audio RTTY|RTTY-Audiospektrum|Espectro de audio RTTY
Auto baud · ricerca|Auto baud · searching|Auto baud · recherche|Auto Baud · Suche|Baudios auto · buscando
Tocca tra le due tracce RTTY|Tap between the two RTTY traces|Touchez entre les deux traces RTTY|Zwischen die beiden RTTY-Spuren tippen|Toca entre las dos trazas RTTY
Clicca a metà tra le due tracce del segnale per centrare Mark e Space.|Click halfway between the two signal traces to align Mark and Space.|Cliquez à mi-chemin entre les deux traces pour aligner Mark et Space.|Klicke mittig zwischen die beiden Signalspuren, um Mark und Space auszurichten.|Haz clic entre las dos trazas para alinear Mark y Space.
In attesa di un segnale RTTY|Waiting for an RTTY signal|En attente d’un signal RTTY|Warte auf ein RTTY-Signal|Esperando una señal RTTY
Voce|Voice|Phonie|Sprache|Voz
CW e RTTY|CW and RTTY|CW et RTTY|CW und RTTY|CW y RTTY
Decoder digitali|Digital decoders|Décodeurs numériques|Digitaldecoder|Decodificadores digitales
SSB auto|Auto SSB|SSB auto|SSB auto|SSB auto
Filtro|Filter|Filtre|Filter|Filtro
Banda|Band|Bande|Band|Banda
Selezione banda|Band selection|Sélection de bande|Bandauswahl|Selección de banda
Selezione banda FT8|FT8 band selection|Sélection de bande FT8|FT8-Bandauswahl|Selección de banda FT8
Stato radio|Radio status|État de la radio|Funkgerätstatus|Estado de la radio
In attesa di un segnale CW|Waiting for a CW signal|En attente d’un signal CW|Warte auf ein CW-Signal|Esperando una señal CW
Seleziona il picco da seguire senza spostare il VFO.|Select a peak to track it without moving the VFO.|Sélectionnez un pic à suivre sans déplacer le VFO.|Wähle ein Signal zum Verfolgen, ohne den VFO zu verstellen.|Selecciona el pico a seguir sin mover el VFO.
Clicca sul picco per portarlo sulla linea gialla.|Click the peak to move it to the yellow line.|Cliquez sur le pic pour le déplacer sur la ligne jaune.|Klicke auf die Spitze, um sie zur gelben Linie zu verschieben.|Haz clic en el pico para moverlo a la línea amarilla.
Centratura CW non disponibile in TRV|CW centering unavailable in TRV|Centrage CW indisponible en TRV|CW-Zentrierung in TRV nicht verfügbar|Centrado CW no disponible en TRV
Tocca il picco → 600 Hz|Tap peak → 600 Hz|Touchez le pic → 600 Hz|Spitze antippen → 600 Hz|Toca el pico → 600 Hz
Potenza impostata|Set power|Puissance réglée|Sendeleistung|Potencia ajustada
Potenza RF|RF power|Puissance RF|HF-Leistung|Potencia RF
Orologio controller|Controller clock|Horloge du contrôleur|Controller-Uhr|Reloj del controlador
Orologio|Clock|Horloge|Uhr|Reloj
NTP sincronizzato|NTP synchronized|NTP synchronisé|NTP synchronisiert|NTP sincronizado
NTP in attesa|Waiting for NTP|En attente de NTP|Warte auf NTP|Esperando NTP
Controller sincronizzato|Controller synchronized|Contrôleur synchronisé|Controller synchronisiert|Controlador sincronizado
Attesa sincronizzazione NTP|Waiting for NTP synchronization|En attente de synchronisation NTP|Warte auf NTP-Synchronisierung|Esperando sincronización NTP
Spettro audio RX|RX audio spectrum|Spectre audio RX|RX-Audiospektrum|Espectro de audio RX
Spettro audio CW|CW audio spectrum|Spectre audio CW|CW-Audiospektrum|Espectro de audio CW
Panorama RF · IC-7300|RF spectrum · IC-7300|Spectre RF · IC-7300|HF-Spektrum · IC-7300|Espectro RF · IC-7300
Nascondi waterfall|Hide waterfall|Masquer le waterfall|Wasserfall ausblenden|Ocultar cascada
Mostra waterfall|Show waterfall|Afficher le waterfall|Wasserfall anzeigen|Mostrar cascada
Solo CQ|CQ only|CQ seulement|Nur CQ|Solo CQ
Lista ›|List ›|Liste ›|Liste ›|Lista ›
Decodifiche FT8|FT8 decodes|Décodages FT8|FT8-Dekodierungen|Decodificaciones FT8
Messaggio|Message|Message|Nachricht|Mensaje
Paese|Country|Pays|Land|País
messaggi|messages|messages|Nachrichten|mensajes
Attesa del primo slot|Waiting for first slot|En attente du premier créneau|Warte auf ersten Zeitschlitz|Esperando el primer intervalo
Profili TRV · IF 28 MHz|TRV profiles · 28 MHz IF|Profils TRV · FI 28 MHz|TRV-Profile · 28 MHz ZF|Perfiles TRV · FI 28 MHz
Attesa slot UTC|Waiting for UTC slot|En attente du créneau UTC|Warte auf UTC-Zeitschlitz|Esperando intervalo UTC
▼ Avanti|▼ Next|▼ Suivant|▼ Weiter|▼ Siguiente
▲ Indietro|▲ Back|▲ Précédent|▲ Zurück|▲ Atrás
Chiudi|Close|Fermer|Schließen|Cerrar
Indietro|Back|Retour|Zurück|Atrás
Indietro al pannello radio|Back to radio panel|Retour au panneau radio|Zurück zum Funkpanel|Volver al panel de radio
Avanti|Next|Suivant|Weiter|Siguiente
Nominativo|Callsign|Indicatif|Rufzeichen|Indicativo
Nominativo FT8|FT8 callsign|Indicatif FT8|FT8-Rufzeichen|Indicativo FT8
Locator FT8|FT8 locator|Locator FT8|FT8-Locator|Locator FT8
Corrispondente|Other station|Correspondant|Gegenstation|Corresponsal
Risposta FT8|FT8 reply|Réponse FT8|FT8-Antwort|Respuesta FT8
Rispondi a|Reply to|Répondre à|Antwort an|Responder a
Avanza auto|Auto advance|Avance auto|Auto-Weiter|Avance auto
Avanza QSO dalle decodifiche|Auto-advance QSO from decodes|Avancer le QSO selon les décodages|QSO anhand von Dekodierungen fortsetzen|Avanzar QSO con las decodificaciones
Rapporto dB|Report dB|Report dB|Rapport dB|Reporte dB
Genera messaggi|Generate messages|Générer les messages|Nachrichten erzeugen|Generar mensajes
Tono TX (Hz)|TX tone (Hz)|Tonalité TX (Hz)|TX-Ton (Hz)|Tono TX (Hz)
Segui tono del CQ|Follow CQ tone|Suivre la tonalité CQ|CQ-Ton folgen|Seguir tono del CQ
Scarica WAV|Download WAV|Télécharger WAV|WAV herunterladen|Descargar WAV
Simula WAV|Test WAV|Simuler WAV|WAV testen|Simular WAV
Trasmetti uno slot|Transmit one slot|Émettre un créneau|Einen Zeitschlitz senden|Transmitir un intervalo
Trasmetti|Transmit|Émettre|Senden|Transmitir
Prova Trasmetti|Test transmit|Tester émission|Senden testen|Probar transmisión
Conferma TX|Confirm TX|Confirmer TX|TX bestätigen|Confirmar TX
Conferma prova|Confirm test|Confirmer le test|Test bestätigen|Confirmar prueba
Annulla TX|Cancel TX|Annuler TX|TX abbrechen|Cancelar TX
Registra QSO|Log QSO|Enregistrer le QSO|QSO protokollieren|Registrar QSO
Scarica log .adi|Download .adi log|Télécharger le log .adi|.adi-Log herunterladen|Descargar registro .adi
Log auto|Auto log|Journal auto|Auto-Log|Registro automático
Ascolta audio RX|Listen to RX audio|Écouter l’audio RX|RX-Audio anhören|Escuchar audio RX
Ferma audio RX|Stop RX audio|Arrêter l’audio RX|RX-Audio stoppen|Detener audio RX
Livello grafico|Display level|Niveau graphique|Anzeigepegel|Nivel gráfico
Lato CW|CW side|Bande CW|CW-Seitenband|Lado CW
Passo|Step|Pas|Schritt|Paso
Sintonizza|Tune|Accorder|Abstimmen|Sintonizar
Frequenza in MHz|Frequency in MHz|Fréquence en MHz|Frequenz in MHz|Frecuencia en MHz
Impostazioni CI-V|CI-V settings|Réglages CI-V|CI-V-Einstellungen|Ajustes CI-V
Configurazione Wi-Fi|Wi-Fi settings|Réglages Wi-Fi|WLAN-Einstellungen|Configuración Wi-Fi
Hotspot Wi-Fi|Wi-Fi hotspot|Point d’accès Wi-Fi|WLAN-Hotspot|Punto de acceso Wi-Fi
Aggiorna reti|Refresh networks|Actualiser les réseaux|Netze aktualisieren|Actualizar redes
Attiva hotspot|Enable hotspot|Activer le point d’accès|Hotspot einschalten|Activar punto de acceso
Disattiva hotspot|Disable hotspot|Désactiver le point d’accès|Hotspot ausschalten|Desactivar punto de acceso
Password Wi-Fi|Wi-Fi password|Mot de passe Wi-Fi|WLAN-Passwort|Contraseña Wi-Fi
Connetti|Connect|Connecter|Verbinden|Conectar
Connesso|Connected|Connecté|Verbunden|Conectado
Disconnetti|Disconnect|Déconnecter|Trennen|Desconectar
Disconnesso|Disconnected|Déconnecté|Getrennt|Desconectado
Verifica|Check|Vérifier|Prüfen|Verificar
Salva|Save|Enregistrer|Speichern|Guardar
Salva QSO|Save QSO|Enregistrer QSO|QSO speichern|Guardar QSO
Annulla|Cancel|Annuler|Abbrechen|Cancelar
Cancella|Clear|Effacer|Löschen|Borrar
Azzera|Clear|Effacer|Löschen|Borrar
Reti|Networks|Réseaux|Netze|Redes
Scegli una rete|Choose a network|Choisir un réseau|Netz auswählen|Elegir una red
Rete|Network|Réseau|Netz|Red
Nome|Name|Nom|Name|Nombre
Nome hotspot (SSID)|Hotspot name (SSID)|Nom du point d’accès (SSID)|Hotspot-Name (SSID)|Nombre del punto de acceso (SSID)
Prepara profilo|Prepare profile|Préparer le profil|Profil vorbereiten|Preparar perfil
Reti Wi-Fi|Wi-Fi networks|Réseaux Wi-Fi|WLAN-Netze|Redes Wi-Fi
Apri selettore bande|Open band selector|Ouvrir la sélection de bande|Bandauswahl öffnen|Abrir selector de bandas
Seleziona modo|Select mode|Choisir le mode|Betriebsart auswählen|Seleccionar modo
Seleziona filtro|Select filter|Choisir le filtre|Filter auswählen|Seleccionar filtro
Spazio|Space|Espace|Leertaste|Espacio
Tocca un CQ|Tap a CQ|Touchez un CQ|CQ antippen|Toca un CQ
Nessun CQ in questo slot|No CQ in this slot|Aucun CQ dans ce créneau|Kein CQ in diesem Zeitschlitz|Ningún CQ en este intervalo
""".strip()
CATALOG = {code: {} for code in LANGUAGES}
for row in LABELS.splitlines():
    source, *labels = row.split("|")
    for code, label in zip(("en", "fr", "de", "es"), labels, strict=True):
        CATALOG[code][source] = label


def current_language():
    try:
        value = LANGUAGE_FILE.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        return "it"
    return value if value in LANGUAGES else "it"


def save_language(language):
    global _language
    if not isinstance(language, str) or language not in LANGUAGES:
        raise ValueError("Lingua non disponibile.")
    LANGUAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", dir=LANGUAGE_FILE.parent, delete=False) as file:
        file.write(language + "\n")
    os.replace(file.name, LANGUAGE_FILE)
    _language = language
    return language


def tr(label, language=None):
    global _language
    if language is None:
        if _language is None:
            _language = current_language()
        language = _language
    return CATALOG[language].get(label, label)


def browser_language_script(language):
    return f"const uiLocale={json.dumps(language)}, uiLabels={json.dumps(CATALOG[language])};"


def flag_image(language, width=48, height=32):
    colors = {"it": ("#008c45", "#fff", "#cd212a"), "fr": ("#0055a4", "#fff", "#ef4135"),
              "de": ("#131313", "#dd0000", "#ffce00"), "es": ("#aa151b", "#f1bf00", "#aa151b")}
    image = Image.new("RGB", (width, height), "#1b4180")
    draw = ImageDraw.Draw(image)
    if language == "en":
        for points in (((0, 0), (width, height)), ((0, height), (width, 0))):
            draw.line(points, fill="#ffffff", width=max(3, height//5))
            draw.line(points, fill="#c8102e", width=max(2, height//12))
        for color, thickness in (("#ffffff", height//3), ("#c8102e", height//5)):
            draw.line((0, height//2, width, height//2), fill=color, width=thickness)
            draw.line((width//2, 0, width//2, height), fill=color, width=thickness)
    else:
        for index, color in enumerate(colors[language]):
            if language in ("it", "fr"):
                draw.rectangle((index*width//3, 0, (index+1)*width//3, height), fill=color)
            else:
                borders = (0, height//4, 3*height//4, height) if language == "es" else (0,height//3,2*height//3,height)
                draw.rectangle((0,borders[index],width,borders[index+1]),fill=color)
    return image
