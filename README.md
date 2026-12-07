# Mars-Rover Teil 1: Sensor-Station

NWT-Projekt von Robin, Felix und Julian. Die Station misst jede Sekunde Temperatur, Luftfeuchte,
Helligkeit und Neigung, zeigt die Werte auf dem Display an und speichert sie als CSV-Datei auf der
SD-Karte. Der ganze Code steckt im Ordner `rover/` (ein Tab pro Teil).

| Tab | Inhalt | Fachverantwortlich |
|---|---|---|
| `feuchtigkeit.ino` | Temperatur und Luftfeuchte (DHT11) | Robin |
| `helligkeit.ino` | Helligkeit in Lux, selbst gebauter Spannungsteiler | Felix |
| `neigung.ino` | Neigung X/Y/Z (Lagesensor MMA7660), Kalibrier-Taste | Julian |
| `rover.ino`, `anzeige.ino`, `speicher.ino`, `uhr.ino` | Hauptprogramm, Display, SD-Karte, Uhr | gemeinsam |

## Verkabelung (Arduino Uno)

| Bauteil | Pin am Bauteil | Arduino |
|---|---|---|
| **LCD-Display 20x4** (I2C-Modul hinten) | GND / VCC | GND / 5V |
| | SDA / SCL | A4 / A5 |
| **Lagesensor MMA7660** | VCC | **3.3V** – nicht 5V! |
| | GND | GND |
| | SDA / SCL | A4 / A5 |
| | INT | bleibt frei |
| **Uhr** (Tiny RTC, 5er-Leiste) | VCC / GND | 5V / GND |
| | SDA / SCL | A4 / A5 |
| | DS | bleibt frei |
| **SD-Modul** (HW-125) | GND / VCC | GND / 5V |
| | MISO / MOSI / SCK / CS | D12 / D11 / D13 / D10 |
| **DHT11** | DATA | D4 |
| | + / − | 5V / GND |
| **Helligkeit** (Spannungsteiler) | 5V → Fotowiderstand → A3 | |
| | A3 → 10-kΩ-Widerstand → GND | |
| **Kalibrier-Taster** | ein Bein / anderes Bein | D2 / GND |

- **I2C:** Display, Lagesensor und Uhr teilen sich SDA und SCL. Auf dem Steckbrett gibt es dafür eine SDA-Reihe
  (mit A4) und eine SCL-Reihe (mit A5). Die zwei unbeschrifteten Pins oben links neben AREF sind dieselben
  Leitungen (1. Pin = SCL, 2. Pin = SDA, gezählt von der USB-Seite).
- **5V und GND** über die Plus- und Minus-Leiste des langen Steckbretts verteilen.
- **Pin 0 und 1 frei lassen**, sonst klappt das Hochladen nicht.
- **3,3 Volt:** Der MMA7660 verträgt höchstens 3,6 V. Display und Uhr halten die I2C-Leitungen auf 5 V.
  Das funktioniert meistens, sauberer wäre ein I2C-Pegelwandler vor dem Lagesensor.
- **Uhr-Batterie:** Viele Tiny-RTC-Module haben eine Ladeschaltung für Akkus (LIR2032). Eine normale CR2032
  darf nicht geladen werden. Mit der Lehrkraft klären, ob die Ladeschaltung entfernt ist.
- **Ohne PC:** Stromversorgung zum Beispiel über eine Powerbank am USB-Anschluss.

## Erste Inbetriebnahme

1. Bibliotheken installieren (siehe unten), Micro-SD-Karte als **FAT32** formatieren und einstecken.
2. Hochladen und den seriellen Monitor öffnen (9600 Baud). Fehlt ein Teil, steht dort z. B.
   „SD-Karte nicht gefunden“. Danach kommen die Kopfzeilen und jede Sekunde eine Messzeile.
3. **Uhr:** Sie stellt sich beim ersten Start selbst auf die Uhrzeit des Laptops. Zum Neu-Stellen
   (z. B. Zeitumstellung) in `uhr.ino` `UHR_STELLEN = true` setzen, hochladen, wieder `false` setzen und
   noch einmal hochladen.
4. **Richtung des Lagesensors testen** (Einstellungen oben in `neigung.ino`):
   - Front anheben, dann muss X positiv werden. Ändert sich stattdessen Y: `ACHSEN_TAUSCHEN = true`.
     Wird X negativ: `X_UMDREHEN = true`.
   - Linke Seite anheben (Rover neigt sich nach rechts), dann muss Y positiv werden. Sonst `Y_UMDREHEN = true`.
5. **Lagesensor kalibrieren:** Rover auf geraden Boden stellen (mit Wasserwaage prüfen) und den Taster
   2 Sekunden gedrückt halten. Auf dem Display steht „Kalibriert!“. Der Nullpunkt bleibt auch nach dem
   Ausschalten gespeichert.
6. **Helligkeit abgleichen:** Mit einer Lux-Messer-App vergleichen. Zeigt der Rover 200 lx und die App 300 lx,
   in `helligkeit.ino` `LUX_KORREKTUR = 1.5` eintragen.

## Display

```
+--------------------+
|Temp:22°C Feucht:45%|
|Helligkeit: 300 lx  |
|X:+12° Y: -3° Z: 12°|   Neigung: X + = bergauf, Y + = rechts, Z = Gesamtneigung
|14:30:05  SD: ok    |   Uhrzeit und ob das Speichern klappt
+--------------------+
```

Fällt ein Sensor aus, steht in seiner Zeile `FEHLER`. Zeigt das Display nur Kästchen oder gar nichts,
erst die Verkabelung prüfen, dann am blauen Drehregler hinten den Kontrast einstellen.

## Gespeicherte Daten (`MESSUNG.CSV`)

Format nach Vorgabe. CO2, Magnetfeld und Farbe messen wir nicht, diese Spalten bleiben leer:

```
"Robin, Felix, Julian"
Zeitstempel,Zeit (in s),Temperatur (in °C),Lichtintensität (in Lux),Luftfeuchte (in %rF),CO2-Konzentration (in %),Neigung X-Achse (in °),Neigung Y-Achse (in °),Neigung Z-Achse (in °),Magnetfeld (in A/m),Farbe (in HEX)
2026-12-07 14:30:05,12,22,300,45,,12,-3,12,,
```

Bei einem Neustart werden die neuen Zeilen hinten angehängt. Fällt ein Sensor aus, steht in seiner Spalte `FEHLER`.

## Helligkeit: Spannungsteiler

Fotowiderstand (LDR) zwischen 5V und A3, 10-kΩ-Widerstand zwischen A3 und GND. Mehr Licht bedeutet
weniger Widerstand im LDR und damit mehr Spannung an A3.

- Spannungsteiler: `U_A3 = 5 V · R_fest / (R_LDR + R_fest)`
- Umgestellt: `R_LDR = R_fest · (1023 − Messwert) / Messwert`
- LDR-Kennlinie: `Lux = 10 · (R10 / R_LDR)^(1/Gamma)`, mit R10 ≈ 15 kΩ und Gamma ≈ 0,6 (GL5528, Datenblatt)

Der 10-kΩ-Widerstand passt gut für Zimmerlicht (bei 300 lx liegen etwa 4,2 V an A3). Bei sehr hellem
Sonnenlicht wird die Messung ungenau, weil die Spannung dann kaum noch steigt.

## Kann-Anforderungen im Code

| Nr. | Anforderung | Umsetzung |
|---|---|---|
| 1 | Echtzeituhr | Zeitstempel mit Datum und Uhrzeit (`uhr.ino`) |
| 2 | Mittelwertbildung | Neigung: 25 Messungen (0,5 s), Helligkeit: 10 Messungen über 20 ms (Begründung im Code) |
| 3 | Fehlererkennung | fehlender Sensor → `FEHLER` auf dem Display und in der CSV-Datei |
| 5 | Statusanzeige | laufende Uhrzeit (Messung läuft), `SD: ok`/`SD: FEHLER`, „Kalibriert!“ |
| 6 | Kalibrierfunktion | Neigung per Taster, Helligkeit per Parameter `LUX_KORREKTUR` |

## Benötigte Bibliotheken

In der Arduino IDE unter *Werkzeuge → Bibliotheken verwalten* installieren:

- **DHT sensor library** (Adafruit), dabei „Adafruit Unified Sensor“ mitinstallieren
- **hd44780** (Bill Perry)
- **RTClib** (Adafruit), dabei „Adafruit BusIO“ mitinstallieren

SD, Wire und EEPROM sind in der Arduino IDE schon enthalten.

## Regeln für den Code

1. Jeder Teil hat einen eigenen Tab mit Funktionen wie `xxxSetup()` und `xxxMessen()`, kein eigenes `setup()`/`loop()`.
2. Keine langen Pausen mit `delay()` in `loop()`, Zeitabstände mit `millis()` regeln. Die zehn
   2-ms-Pausen beim Mitteln der Helligkeit sind so kurz, dass sie nicht stören.
3. Namen mit Präfix (`helligkeitPin` statt `sensor`), damit nichts doppelt heißt.
4. Texte für den seriellen Monitor in `F("...")` schreiben, das spart Arbeitsspeicher.
5. Neue Pins in die Verkabelungs-Tabelle eintragen.
