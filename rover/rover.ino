/*
  Mars-Rover Teil 1: Sensor-Station – Hauptprogramm
  =================================================
  Gemeinsamer Teil: Robin, Felix, Julian

  Misst jede Sekunde alle Werte, zeigt sie auf dem Display an und speichert sie als
  CSV-Datei auf der SD-Karte. Läuft auch ohne PC, z. B. mit einer Powerbank.

  Tabs:
    feuchtigkeit.ino – Temperatur und Luftfeuchte (DHT11)             – Robin
    helligkeit.ino   – Helligkeit, selbst gebauter Spannungsteiler    – Felix
    neigung.ino      – Neigung (Lagesensor MMA7660), Kalibrier-Taste  – Julian
    anzeige.ino      – LCD-Display 20x4                               – gemeinsam
    speicher.ino     – SD-Karte (CSV-Datei)                           – gemeinsam
    uhr.ino          – Echtzeituhr                                    – gemeinsam

  Benötigte Bibliotheken (Werkzeuge -> Bibliotheken verwalten):
    - DHT sensor library (Adafruit), dazu "Adafruit Unified Sensor"
    - hd44780 (Bill Perry)
    - RTClib (Adafruit)
  SD, Wire und EEPROM sind in der Arduino IDE schon enthalten.
*/

const unsigned long MESSINTERVALL_MS = 1000;  // jede Sekunde messen und speichern

unsigned long letzteMessung = 0;
float temperatur = NAN;  // NAN = (noch) kein gültiger Wert
float feuchtigkeit = NAN;
float lux = NAN;

void setup() {
  Serial.begin(9600);
  delay(500);  // Sensoren nach dem Einschalten kurz zur Ruhe kommen lassen
  neigungSetup();
  feuchtigkeitSetup();
  uhrSetup();
  speicherSetup();
  anzeigeSetup();
}

void loop() {
  // Lagesensor und Kalibrier-Taste werden ständig abgefragt
  neigungUpdate();

  // Messtakt: jede Sekunde messen und speichern
  if (millis() - letzteMessung >= MESSINTERVALL_MS) {
    letzteMessung = millis();
    temperatur = temperaturMessen();
    feuchtigkeit = feuchtigkeitMessen();
    lux = helligkeitMessen();
    messwerteSpeichern(temperatur, lux, feuchtigkeit);
  }

  // Display: zeigt immer die neuesten Werte
  anzeigeUpdate(temperatur, feuchtigkeit, lux);
}
