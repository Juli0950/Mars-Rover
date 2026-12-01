/*
  Mars-Rover – Hauptprogramm
  ==========================
  Liest alle Sensoren aus und zeigt die Werte im seriellen Monitor (9600 Baud)
  und auf dem LCD-Display an.

  Jeder Teil hat seinen eigenen Tab:
    neigung.ino       – Lagesensor MMA7660 (Neigung in Grad)  (I2C: SDA an A4, SCL an A5)
    helligkeit.ino    – Helligkeitssensor in Lux              (Pin A3)
    feuchtigkeit.ino  – Temperatur/Feuchtigkeit DHT11         (Pin D4)
    anzeige.ino       – LCD-Display 20x4 mit I2C              (I2C: SDA und SCL)

  Benötigte Bibliotheken (Werkzeuge -> Bibliotheken verwalten):
    - DHT sensor library (von Adafruit), dazu "Adafruit Unified Sensor" mitinstallieren
    - hd44780 (von Bill Perry)
  (Bounce2 wird nicht mehr gebraucht.)

  Wichtig: Kein delay() in loop()! Wann welcher Sensor ausgelesen wird,
  wird unten mit millis() geregelt.
*/

// ---------- Einstellungen ----------
const bool KIPPWARNUNG = true;      // true = "KIPPGEFAHR" auf dem Display, wenn der Rover zu schräg steht
const float KIPPWINKEL = 30;        // ab so viel Grad (bergauf, bergab oder seitlich)
const bool REKORD_ANZEIGEN = true;  // true = steilsten Hang bergauf/bergab auf dem Display zeigen

const unsigned long HELLIGKEIT_INTERVALL_MS = 500;     // alle 0,5 Sekunden
const unsigned long FEUCHTIGKEIT_INTERVALL_MS = 2000;  // alle 2 Sekunden (öfter kann der DHT11 nicht)
const unsigned long NEIGUNG_AUSGABE_MS = 500;          // Neigung alle 0,5 Sekunden im seriellen Monitor

unsigned long letzteHelligkeitMessung = 0;
unsigned long letzteFeuchtigkeitMessung = 0;
unsigned long letzteNeigungAusgabe = 0;

// Die letzten Messwerte, damit das Display sie jederzeit anzeigen kann
float aktuelleLux = 0;
float aktuelleTemperatur = NAN;    // NAN = noch kein Wert gemessen
float aktuelleFeuchtigkeit = NAN;
bool kippgefahr = false;

void setup() {
  Serial.begin(9600);
  delay(500);  // Sensoren nach dem Einschalten kurz zur Ruhe kommen lassen
  neigungSetup();
  feuchtigkeitSetup();
  anzeigeSetup();
  Serial.println("Rover bereit");
}

void loop() {
  unsigned long jetzt = millis();

  // Neigung: der Sensor wird alle 20 ms gelesen und geglättet
  neigungUpdate();
  float neigung = neigungLaengs();
  float seite = neigungSeite();

  // Kippwarnung (ist der Winkel unbekannt, gibt es keine Warnung)
  bool zuSchraeg = KIPPWARNUNG && (fabs(neigung) > KIPPWINKEL || fabs(seite) > KIPPWINKEL);
  if (zuSchraeg != kippgefahr) {
    kippgefahr = zuSchraeg;
    Serial.println(kippgefahr ? "ACHTUNG: Kippgefahr!" : "Kippgefahr vorbei");
  }

  if (jetzt - letzteNeigungAusgabe >= NEIGUNG_AUSGABE_MS) {
    letzteNeigungAusgabe = jetzt;
    if (isnan(neigung)) {
      Serial.println("Neigung: kein Messwert");
    } else {
      Serial.print("Neigung: ");
      Serial.print(neigung, 1);
      Serial.print("° (");
      Serial.print(neigungRichtung(neigung));
      Serial.print(")   Seitlich: ");
      Serial.print(seite, 1);
      Serial.print("° (");
      Serial.print(seiteRichtung(seite));
      Serial.println(")");
    }
  }

  // Helligkeit: alle 0,5 Sekunden
  if (jetzt - letzteHelligkeitMessung >= HELLIGKEIT_INTERVALL_MS) {
    letzteHelligkeitMessung = jetzt;
    aktuelleLux = helligkeitMessen();
    Serial.print("Helligkeit: ");
    Serial.print(aktuelleLux, 0);  // 0 Nachkommastellen
    Serial.println(" lx");
  }

  // Temperatur und Feuchtigkeit: alle 2 Sekunden
  if (jetzt - letzteFeuchtigkeitMessung >= FEUCHTIGKEIT_INTERVALL_MS) {
    letzteFeuchtigkeitMessung = jetzt;
    aktuelleTemperatur = temperaturMessen();
    aktuelleFeuchtigkeit = feuchtigkeitMessen();

    if (isnan(aktuelleTemperatur) || isnan(aktuelleFeuchtigkeit)) {
      Serial.println("Feuchtigkeitssensor: Fehler beim Lesen (Verkabelung pruefen)");
    } else {
      Serial.print("Temperatur: ");
      Serial.print(aktuelleTemperatur);
      Serial.println(" °C");

      Serial.print("Feuchtigkeit: ");
      Serial.print(aktuelleFeuchtigkeit);
      Serial.println(" %");
    }
  }

  // Display: zeigt immer die neuesten Werte (macht nichts, wenn kein LCD angeschlossen ist)
  anzeigeUpdate(aktuelleFeuchtigkeit, aktuelleTemperatur, aktuelleLux, neigung, seite, kippgefahr);
}
