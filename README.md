# Mars-Rover

NWT-Projekt: Arduino-Code für unseren Mars-Rover. Der ganze Code steckt im Ordner `rover/`
(ein Tab pro Sensor).

## Verkabelung (Arduino Uno)

| Bauteil | Pin am Bauteil | Arduino |
|---|---|---|
| **LCD-Display 20x4** (I2C-Modul hinten) | GND | GND (obere Leiste, neben AREF) |
| | VCC | 5V-Reihe am Steckbrett |
| | SDA | SDA (obere Leiste, 2. Pin von links) |
| | SCL | SCL (obere Leiste, 1. Pin von links) |
| **Lagesensor MMA7660** | VCC | **3.3V** – nicht 5V! |
| | GND | GND (untere Leiste) |
| | SDA | A4 |
| | SCL | A5 |
| | INT | bleibt frei |
| **Temperatur/Feuchtigkeit DHT11** | DATA / S | D4 |
| | + / − | 5V-Reihe / GND-Reihe am Steckbrett |
| **Helligkeitssensor** | S | A3 |
| | + / − | 5V-Reihe / GND-Reihe am Steckbrett |

**Steckbrett:** Auf dem kleinen Steckbrett sind immer 5 Löcher in einer Reihe verbunden (bis zur Mitte).
Eine Reihe wird die **5V-Reihe** (Kabel vom Arduino-5V), eine die **GND-Reihe** (Kabel vom zweiten GND
unten am Arduino). Daran kommen 5V von Display, DHT11 und Helligkeitssensor und GND von DHT11 und Helligkeitssensor.

**Warum so:** Display und Lagesensor hängen beide am I2C-Bus. Der Uno hat dafür zwei Anschlüsse:
die zwei unbeschrifteten Pins oben links neben AREF (SCL, SDA) und A4/A5. Innen sind sie verbunden.
So braucht jedes I2C-Gerät eigene Pins, und auf dem Steckbrett müssen nur 5V und GND verteilt werden.
Funktioniert das Display an den oberen Pins nicht („Kein LCD gefunden“), steckt SDA/SCL
über das Steckbrett mit an A4/A5.

**3,3 Volt:** Der MMA7660 verträgt höchstens 3,6 V, deshalb VCC an 3.3V. Das Display hält die
I2C-Leitungen auf 5 V. Das funktioniert meistens, sauberer wäre aber ein I2C-Pegelwandler zwischen
Sensor und Arduino.

## Aufbau auf der Platte

```
                 vorne (Fahrtrichtung)
   +------------------------------------------+
   | [Helligkeit]                   [DHT11]   |  am Rand, frei, NICHT unter dem Display
   |                                          |
   |          [MMA7660]                       |  flach, festgeschraubt, X-Achse nach vorne
   |                                          |
   |  [Steckbrett]   [   Arduino Uno   ]      |
   |                 [                 ]=USB  |  USB-Buchse zum Rand
   |                                          |
   |   /////// LCD schräg darüber ///////     |  Halter hinten
   +------------------------------------------+
                      hinten
```

- **Helligkeitssensor:** zeigt nach oben, nicht im Schatten des Displays und nicht direkt neben dessen
  Beleuchtung (sonst misst er das Display-Licht mit).
- **DHT11:** am Rand mit Luft drumherum. Nicht neben den Spannungsregler des Arduino (neben der runden
  Strombuchse, wird warm) und nicht unter das Display.
- **MMA7660:** flach liegend (Bauteile nach oben), mit den zwei Löchern festschrauben, möglichst mittig.
  Nicht an den Display-Halter, der wackelt. Die X-Achse zeigt in Fahrtrichtung.
- **Arduino:** USB-Buchse zum Rand, damit man Code hochladen kann, ohne etwas abzubauen.
- **Display:** Die 4 Kabel zum Display mit Kabelbindern bündeln. Am I2C-Modul sind Stifte, also Kabel mit Buchse auf der einen und Stecker auf der anderen Seite nehmen.

## Lagesensor einrichten (einmalig)

1. Code hochladen und den seriellen Monitor öffnen (9600 Baud). Dort muss „Lagesensor gefunden“ stehen.
2. **Richtung testen**, Einstellungen oben in `rover/neigung.ino`:
   - Front anheben, dann muss „bergauf“ kommen. Reagiert stattdessen „Seitlich“: `ACHSEN_TAUSCHEN = true`.
     Kommt „bergab“: `NEIGUNG_UMDREHEN = true`.
   - Linke Seite anheben (Rover hängt nach rechts), dann muss „rechts“ kommen. Sonst `SEITE_UMDREHEN = true`.
3. **Nullpunkt:** Rover auf geraden Boden stellen und im seriellen Monitor ablesen, was bei „Neigung“ und
   „Seitlich“ steht, z. B. `-2.7` und `1.0`. Diese Zahlen genau so bei `NULLPUNKT_NEIGUNG` und
   `NULLPUNKT_SEITE` eintragen und neu hochladen. Danach zeigt er auf geradem Boden 0°.

Der MMA7660 kennt nur 64 Stufen, die Winkel stimmen deshalb nur auf etwa ±1–2°. Beim Anfahren, Bremsen und
auf holprigem Boden misst er die Ruckler mit. Am genauesten ist er, wenn der Rover steht.

## Display

Sunstar 2004A (20 Zeichen × 4 Zeilen) mit I2C-Modul. In `rover/anzeige.ino` oben umschaltbar:

```
Balkenanzeige (true)            Nur Werte (false)
+--------------------+          +--------------------+
|Temp:22°C Feucht:45%|          |Temp:22°C Feucht:45%|
|Hell:  300lx ###    |          |Helligkeit: 300 lx  |
|Bergauf: 12° ##     |          |Neigung: 12° bergauf|
|Seite li: 3° #      |          |Seitlich: 3° links  |
+--------------------+          +--------------------+
```

Einstellungen oben in `rover/rover.ino`:

- `REKORD_ANZEIGEN`: Die erste Zeile wechselt alle 3 Sekunden mit dem steilsten Hang seit dem Einschalten
  („Max: 24° auf,  9° ab“).
- `KIPPWARNUNG` / `KIPPWINKEL`: Ab 30° (bergauf, bergab oder seitlich) blinkt „!! KIPPGEFAHR !!“.

Ist beim Start kein Display angeschlossen, läuft der Rover normal weiter.
Zeigt das Display nur Kästchen oder gar nichts, am blauen Drehregler hinten den Kontrast einstellen.

## Helligkeit in Lux

Der Code rechnet den Messwert des Fotowiderstands in Lux um. Ein Fotowiderstand ist aber kein
Messgerät, die Werte sind nur ungefähr richtig. Einstellungen oben in `rover/helligkeit.ino`:

- **Richtung prüfen:** Hand über den Sensor halten, dann muss der Lux-Wert kleiner werden.
  Wird er größer, `LDR_AN_GND` von `true` auf `false` ändern.
- `VORWIDERSTAND`: der feste Widerstand neben dem Fotowiderstand (beim KY-018 10 kΩ, Aufdruck „103“).
- `LUX_KORREKTUR`: Mit einem Lux-Messgerät oder einer Lux-Messer-App auf dem Handy vergleichen.
  Zeigt der Rover 200 lx und das Messgerät 300 lx, dann `1.5` eintragen.

## Benötigte Bibliotheken

In der Arduino IDE unter *Werkzeuge → Bibliotheken verwalten* installieren:

- **DHT sensor library** (von Adafruit) – dabei „Adafruit Unified Sensor“ mitinstallieren
- **hd44780** (von Bill Perry) – für das LCD-Display

Der Lagesensor braucht keine extra Bibliothek. Bounce2 wird nicht mehr gebraucht.

## Regeln für neue Sensoren

1. Eigener Tab im Ordner `rover/`, mit Funktionen wie `xxxSetup()` und `xxxMessen()` – kein eigenes `setup()`/`loop()`.
2. Kein `delay()` in `loop()` – Zeitabstände mit `millis()` regeln.
3. Namen mit Präfix (`helligkeitPin` statt `sensor`), damit nichts doppelt heißt.
4. `Serial.begin()` nur im Hauptprogramm.
5. Pins oben in der Verkabelungs-Tabelle eintragen, damit kein Pin doppelt belegt wird.
