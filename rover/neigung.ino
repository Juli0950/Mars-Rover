/*
  Neigung mit dem Lagesensor MMA7660 (3 Achsen) und Kalibrier-Taste
  Fachverantwortlich: Julian

  Braucht keine extra Bibliothek (Wire und EEPROM sind in der Arduino IDE enthalten).
  Anschluss: VCC -> 3.3V (NICHT 5V!), GND -> GND, SDA -> A4, SCL -> A5, INT bleibt frei
             Taster: ein Bein an D2, das andere an GND
  Einbau:    flach auf die Platte (Bauteile nach oben), festgeschraubt, X-Achse in Fahrtrichtung

  So wird aus dem Messwert ein Winkel:
    1. Rohwert -> Beschleunigung:  a = Rohwert / 21,33   (in g, 1 g = 9,81 m/s²)
       21,33 Stufen pro g ist die Empfindlichkeit aus dem Datenblatt (Messbereich ±1,5 g, 6 Bit).
    2. Beschleunigung -> Winkel (schiefe Ebene): Ist der Rover um den Winkel α geneigt, wirkt
       auf die Achse der Anteil  a = g · sin(α)  der Erdbeschleunigung. Also:  α = arcsin(a / g)
  Ergebnis:
    Neigung X:  + = bergauf (Front höher),  - = bergab
    Neigung Y:  + = nach rechts geneigt,    - = nach links geneigt
    Neigung Z:  Gesamtneigung, also wie weit der Rover insgesamt schräg steht (0° = gerade)
  Eine Drehung um die senkrechte Achse (Himmelsrichtung) kann der Sensor nicht messen,
  dafür bräuchte man einen Kompass.

  Kalibrieren: Rover auf geraden Boden stellen (mit Wasserwaage prüfen = Referenz) und
  den Taster 2 Sekunden gedrückt halten. Die aktuelle Lage wird zum Nullpunkt und im
  EEPROM gespeichert, sie bleibt also auch nach dem Ausschalten erhalten.
*/
#include <Wire.h>
#include <EEPROM.h>

// ---------- Einbau-Richtung (nach dem ersten Hochladen testen) ----------
// 1. Front anheben -> X muss positiv werden.
//      Ändert sich stattdessen Y:  ACHSEN_TAUSCHEN = true
//      X wird negativ:             X_UMDREHEN = true
// 2. Linke Seite anheben (Rover neigt sich nach rechts) -> Y muss positiv werden.
//      Y wird negativ:             Y_UMDREHEN = true
const bool ACHSEN_TAUSCHEN = false;
const bool X_UMDREHEN = false;
const bool Y_UMDREHEN = false;

// ---------- Mittelwert ----------
// Alle 20 ms eine Messung, 25 Messungen werden gemittelt = ein Wert pro halbe Sekunde.
// Begründung: Der Sensor schwankt um ±1 Stufe (ca. 3°). Über 25 Messungen gemittelt wird
// der Wert ruhig, und die Anzeige reagiert trotzdem schon nach einer halben Sekunde.
const unsigned long LAGE_INTERVALL_MS = 20;
const int ANZAHL_MITTELWERT = 25;

const float STUFEN_PRO_G = 21.33;   // Empfindlichkeit laut Datenblatt: 21,33 Stufen = 1 g

// I2C-Adresse laut Datenblatt, fest eingebaut (0x50 ist der Speicherchip auf dem Uhr-Modul)
const byte MMA7660_ADRESSE = 0x4C;
const int TASTER_PIN = 2;
const unsigned long TASTER_HALTEN_MS = 2000;

bool lageVorhanden = false;   // Sensor beim Start gefunden?
bool lageGueltig = false;     // gibt es gerade gültige Messwerte?
int fehlversuche = 0;
unsigned long letzteLageMessung = 0;
long summeX = 0, summeY = 0;  // Summen für den Mittelwert
int anzahl = 0;
float rohX = 0, rohY = 0;     // Winkel ohne Kalibrierung
float nullX = 0, nullY = 0;   // Nullpunkt aus der Kalibrierung
unsigned long tasterStart = 0;
unsigned long kalibriertUm = 0;

void neigungSetup() {
  pinMode(TASTER_PIN, INPUT_PULLUP);  // Taster nicht gedrückt = HIGH, gedrückt = LOW

  // gespeicherten Nullpunkt aus dem EEPROM holen (Adresse 0 und 4, je 4 Byte)
  EEPROM.get(0, nullX);
  EEPROM.get(4, nullY);
  if (isnan(nullX) || isnan(nullY) || fabs(nullX) > 45 || fabs(nullY) > 45) {
    nullX = 0;  // noch nie kalibriert (EEPROM leer) oder unsinnige Werte
    nullY = 0;
  }

  Wire.begin();
  Wire.beginTransmission(MMA7660_ADRESSE);
  if (Wire.endTransmission() != 0) {
    Serial.println(F("Lagesensor MMA7660 nicht gefunden"));
    return;
  }
  lageVorhanden = true;
  mmaSchreiben(0x07, 0x00);  // MODE: Standby (nur so lassen sich Einstellungen ändern)
  mmaSchreiben(0x08, 0x01);  // SR: 64 Messungen pro Sekunde
  mmaSchreiben(0x07, 0x01);  // MODE: messen
}

// Liest den Sensor und prüft den Taster. Bei jedem loop()-Durchlauf aufrufen.
void neigungUpdate() {
  tasterPruefen();
  if (!lageVorhanden || millis() - letzteLageMessung < LAGE_INTERVALL_MS) return;
  letzteLageMessung = millis();

  int x, y;
  if (!mmaLesen(x, y)) {
    fehlversuche++;
    if (fehlversuche >= 25) lageGueltig = false;  // eine halbe Sekunde nichts -> Fehler
    return;
  }
  fehlversuche = 0;

  // aufsummieren, bis ANZAHL_MITTELWERT Messungen zusammen sind
  summeX += x;
  summeY += y;
  anzahl++;
  if (anzahl < ANZAHL_MITTELWERT) return;

  // Mittelwert der Rohwerte, gleich umgerechnet in Beschleunigung (in g)
  float ax = summeX / (anzahl * STUFEN_PRO_G);
  float ay = summeY / (anzahl * STUFEN_PRO_G);
  summeX = 0;
  summeY = 0;
  anzahl = 0;

  if (ACHSEN_TAUSCHEN) {
    float tausch = ax;
    ax = ay;
    ay = tausch;
  }
  rohX = winkelAusBeschleunigung(ax);
  rohY = winkelAusBeschleunigung(ay);
  if (X_UMDREHEN) rohX = -rohX;
  if (Y_UMDREHEN) rohY = -rohY;
  lageGueltig = true;
}

// Rückgabe: Neigung X in Grad (+ = bergauf), oder NAN bei einem Fehler
float neigungX() {
  return lageGueltig ? rohX - nullX : NAN;
}

// Rückgabe: Neigung Y in Grad (+ = rechts), oder NAN bei einem Fehler
float neigungY() {
  return lageGueltig ? rohY - nullY : NAN;
}

// Schiefe Ebene: a = g · sin(Winkel)  ->  Winkel = arcsin(a / g). Weil a schon in g ist: arcsin(a)
float winkelAusBeschleunigung(float a) {
  if (a > 1) a = 1;    // mehr als 1 g kommt nur beim Ruckeln vor, arcsin geht nur bis 1
  if (a < -1) a = -1;
  return degrees(asin(a));
}

// Rückgabe: Gesamtneigung in Grad (0 = gerade), oder NAN bei einem Fehler
// Die drei Anteile der Erdanziehung ergeben zusammen wieder 1 g (Pythagoras in 3D):
//   sin²(X) + sin²(Y) + cos²(Z) = 1   ->   Z = acos( Wurzel(1 - sin²(X) - sin²(Y)) )
float neigungZ() {
  if (!lageGueltig) return NAN;
  float sx = sin(radians(neigungX()));
  float sy = sin(radians(neigungY()));
  float rest = 1 - sx * sx - sy * sy;
  if (rest < 0) rest = 0;  // kann durch Rundung minimal unter 0 rutschen
  return degrees(acos(sqrt(rest)));
}

// ---------- Kalibrierung ----------

// Taster 2 Sekunden gedrückt halten = aktuelle Lage wird zum Nullpunkt
void tasterPruefen() {
  if (digitalRead(TASTER_PIN) == HIGH) {  // nicht gedrückt: Startzeit immer neu setzen
    tasterStart = millis();
    return;
  }
  if (millis() - tasterStart < TASTER_HALTEN_MS || !lageGueltig) return;

  nullX = rohX;
  nullY = rohY;
  EEPROM.put(0, nullX);  // im EEPROM speichern, damit es nach dem Ausschalten noch da ist
  EEPROM.put(4, nullY);
  kalibriertUm = millis();
  tasterStart = millis();  // weiter gedrückt halten -> erst nach 2 Sekunden wieder
  Serial.println(F("Neigungssensor kalibriert"));
}

// Rückgabe: true in den ersten 3 Sekunden nach dem Kalibrieren (für die Anzeige)
bool neigungGeradeKalibriert() {
  return kalibriertUm != 0 && millis() - kalibriertUm < 3000;
}

// ---------- Kommunikation mit dem MMA7660 ----------

void mmaSchreiben(byte registerNr, byte wert) {
  Wire.beginTransmission(MMA7660_ADRESSE);
  Wire.write(registerNr);
  Wire.write(wert);
  Wire.endTransmission();
}

// Liest X und Y (Z braucht man für die Winkel nicht). Rückgabe: true, wenn die Werte gültig sind
bool mmaLesen(int& x, int& y) {
  Wire.beginTransmission(MMA7660_ADRESSE);
  Wire.write((byte)0x00);  // ab Register 0 lesen: erst X, dann Y
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((uint8_t)MMA7660_ADRESSE, (uint8_t)2) != 2) return false;

  byte rohwertX = Wire.read();
  byte rohwertY = Wire.read();

  // Bit 6 gesetzt = der Sensor schreibt gerade einen neuen Wert -> diese Messung verwerfen
  if ((rohwertX | rohwertY) & 0x40) return false;

  x = mmaZahl(rohwertX);
  y = mmaZahl(rohwertY);
  return true;
}

// Die unteren 6 Bit sind eine Zahl von -32 bis 31 (STUFEN_PRO_G = 21,33 davon sind 1 g)
int mmaZahl(byte rohwert) {
  int wert = rohwert & 0x3F;
  if (wert >= 32) wert -= 64;
  return wert;
}
