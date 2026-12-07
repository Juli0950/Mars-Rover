/*
  Neigung mit dem Lagesensor MMA7660 (3 Achsen) und Kalibrier-Taste
  Fachverantwortlich: Julian

  Braucht keine extra Bibliothek (Wire und EEPROM sind in der Arduino IDE enthalten).
  Anschluss: VCC -> 3.3V (NICHT 5V!), GND -> GND, SDA -> A4, SCL -> A5, INT bleibt frei
             Taster: ein Bein an D2, das andere an GND
  Einbau:    flach auf die Platte (Bauteile nach oben), festgeschraubt, X-Achse in Fahrtrichtung

  Der Sensor misst, wie stark die Erdanziehung (1 g) an jeder seiner drei Achsen zieht.
  Daraus werden drei Winkel berechnet:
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

const byte MMA7660_ADRESSE = 0x4C;  // I2C-Adresse (Display und Uhr haben andere)
const int TASTER_PIN = 2;
const unsigned long TASTER_HALTEN_MS = 2000;

bool lageVorhanden = false;   // Sensor beim Start gefunden?
bool lageGueltig = false;     // gibt es gerade gültige Messwerte?
int fehlversuche = 0;
unsigned long letzteLageMessung = 0;
long summeX = 0, summeY = 0, summeZ = 0;  // Summen für den Mittelwert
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

  int x, y, z;
  if (!mmaLesen(x, y, z)) {
    fehlversuche++;
    if (fehlversuche >= 25) lageGueltig = false;  // eine halbe Sekunde nichts -> Fehler
    return;
  }
  fehlversuche = 0;

  // aufsummieren, bis ANZAHL_MITTELWERT Messungen zusammen sind
  summeX += x;
  summeY += y;
  summeZ += z;
  anzahl++;
  if (anzahl < ANZAHL_MITTELWERT) return;

  float mx = (float)summeX / anzahl;
  float my = (float)summeY / anzahl;
  float mz = (float)summeZ / anzahl;
  summeX = 0;
  summeY = 0;
  summeZ = 0;
  anzahl = 0;

  if (ACHSEN_TAUSCHEN) {
    float tausch = mx;
    mx = my;
    my = tausch;
  }
  // Winkel jeder Achse zur Waagerechten. Die beiden anderen Achsen zusammen ergeben
  // nach Pythagoras die "waagerechte" Seite des Dreiecks.
  rohX = degrees(atan2(mx, sqrt(my * my + mz * mz)));
  rohY = degrees(atan2(my, sqrt(mx * mx + mz * mz)));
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

// Liest X, Y und Z. Rückgabe: true, wenn die Werte gültig sind
bool mmaLesen(int& x, int& y, int& z) {
  Wire.beginTransmission(MMA7660_ADRESSE);
  Wire.write((byte)0x00);  // ab Register 0 lesen: X, dann Y, dann Z
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((uint8_t)MMA7660_ADRESSE, (uint8_t)3) != 3) return false;

  byte rohwertX = Wire.read();
  byte rohwertY = Wire.read();
  byte rohwertZ = Wire.read();

  // Bit 6 gesetzt = der Sensor schreibt gerade einen neuen Wert -> diese Messung verwerfen
  if ((rohwertX | rohwertY | rohwertZ) & 0x40) return false;

  x = mmaZahl(rohwertX);
  y = mmaZahl(rohwertY);
  z = mmaZahl(rohwertZ);
  return true;
}

// Die unteren 6 Bit sind eine Zahl von -32 bis 31 (21 entspricht der Erdanziehung 1 g)
int mmaZahl(byte rohwert) {
  int wert = rohwert & 0x3F;
  if (wert >= 32) wert -= 64;
  return wert;
}
