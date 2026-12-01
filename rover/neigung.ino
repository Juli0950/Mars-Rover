/*
  Neigung mit dem Lagesensor MMA7660 (3 Achsen) – braucht keine extra Bibliothek
  ===============================================================================
  Der Sensor misst, in welche Richtung die Schwerkraft zieht. Daraus rechnet der Code
  zwei Winkel in Grad aus:
    Neigung:   + = bergauf (Front höher),  - = bergab (Front tiefer)
    Seitlich:  + = rechts (hängt nach rechts),  - = links

  Verkabelung: VCC -> 3.3V (NICHT 5V!), GND -> GND, SDA -> A4, SCL -> A5, INT bleibt frei
  Einbau: flach auf die Platte (Bauteile nach oben), fest anschrauben, X-Achse in Fahrtrichtung

  Hinweis: Der MMA7660 kennt nur 64 Stufen. Auf fast geradem Boden springt der Winkel
  deshalb in Schritten von ca. 3°. Das Glätten unten macht die Anzeige ruhiger.
*/
#include <Wire.h>

// ---------- Einbau-Richtung (nach dem ersten Hochladen testen) ----------
// 1. Front anheben -> es muss "bergauf" angezeigt werden.
//      Ändert sich stattdessen "Seitlich":  ACHSEN_TAUSCHEN = true
//      Es wird "bergab" angezeigt:          NEIGUNG_UMDREHEN = true
// 2. Linke Seite anheben (Rover hängt nach rechts) -> es muss "rechts" angezeigt werden.
//      Es wird "links" angezeigt:           SEITE_UMDREHEN = true
const bool ACHSEN_TAUSCHEN = false;
const bool NEIGUNG_UMDREHEN = false;
const bool SEITE_UMDREHEN = false;

// ---------- Nullpunkt (einmal kalibrieren) ----------
// Rover auf geraden Boden stellen und im seriellen Monitor ablesen, was bei "Neigung"
// und "Seitlich" steht. Diese Zahlen genau so hier eintragen (mit Minus, falls eins davor steht).
const float NULLPUNKT_NEIGUNG = 0.0;
const float NULLPUNKT_SEITE = 0.0;

// ---------- Glätten ----------
const unsigned long LAGE_INTERVALL_MS = 20;  // alle 20 ms einen Messwert lesen
const float GLAETTUNG = 0.1;  // kleiner = ruhiger, aber träger (0.05) / größer = schneller, aber zappeliger (0.3)

// ---------- Sensor ----------
const byte MMA7660_ADRESSE = 0x4C;  // I2C-Adresse (das Display hat eine andere, deshalb kein Problem)

bool lageVorhanden = false;   // Sensor beim Start gefunden?
bool lageGueltig = false;     // gibt es gerade gültige Messwerte?
int fehlversuche = 0;
unsigned long letzteLageMessung = 0;
float glattX, glattY, glattZ;  // geglättete Messwerte der drei Achsen
float rekordBergauf = 0;       // steilster Hang seit dem Einschalten
float rekordBergab = 0;

void neigungSetup() {
  Wire.begin();
  Wire.beginTransmission(MMA7660_ADRESSE);
  if (Wire.endTransmission() != 0) {
    Serial.println("Lagesensor MMA7660 nicht gefunden (Verkabelung pruefen)");
    return;
  }
  lageVorhanden = true;
  mmaSchreiben(0x07, 0x00);  // MODE: Standby (nur so lassen sich Einstellungen ändern)
  mmaSchreiben(0x08, 0x01);  // SR: 64 Messungen pro Sekunde
  mmaSchreiben(0x07, 0x01);  // MODE: messen
  Serial.println("Lagesensor gefunden");
}

// Liest den Sensor und glättet die Werte. Bei jedem loop()-Durchlauf aufrufen.
void neigungUpdate() {
  if (!lageVorhanden) return;
  if (millis() - letzteLageMessung < LAGE_INTERVALL_MS) return;
  letzteLageMessung = millis();

  int x, y, z;
  if (!mmaLesen(x, y, z)) {
    fehlversuche++;
    if (fehlversuche >= 25) lageGueltig = false;  // eine halbe Sekunde lang nichts -> ungültig
    return;
  }
  fehlversuche = 0;

  if (!lageGueltig) {
    // erster Messwert: Glätten damit beginnen
    glattX = x;
    glattY = y;
    glattZ = z;
    lageGueltig = true;
  } else {
    // jeder neue Messwert zieht den geglätteten Wert ein Stück in seine Richtung
    glattX += GLAETTUNG * (x - glattX);
    glattY += GLAETTUNG * (y - glattY);
    glattZ += GLAETTUNG * (z - glattZ);
  }

  // steilsten Hang merken
  float neigung = neigungLaengs();
  if (neigung > rekordBergauf) rekordBergauf = neigung;
  if (-neigung > rekordBergab) rekordBergab = -neigung;
}

// Rückgabe: Neigung in Grad (+ = bergauf, - = bergab), NAN wenn kein Messwert
float neigungLaengs() {
  if (!lageGueltig) return NAN;
  float vor = ACHSEN_TAUSCHEN ? glattY : glattX;   // Achse in Fahrtrichtung
  float quer = ACHSEN_TAUSCHEN ? glattX : glattY;  // Achse quer dazu
  float winkel = degrees(atan2(vor, sqrt(quer * quer + glattZ * glattZ)));
  if (NEIGUNG_UMDREHEN) winkel = -winkel;
  return winkel - NULLPUNKT_NEIGUNG;
}

// Rückgabe: seitliche Neigung in Grad (+ = rechts, - = links), NAN wenn kein Messwert
float neigungSeite() {
  if (!lageGueltig) return NAN;
  float vor = ACHSEN_TAUSCHEN ? glattY : glattX;
  float quer = ACHSEN_TAUSCHEN ? glattX : glattY;
  float winkel = degrees(atan2(quer, sqrt(vor * vor + glattZ * glattZ)));
  if (SEITE_UMDREHEN) winkel = -winkel;
  return winkel - NULLPUNKT_SEITE;
}

float neigungRekordBergauf() { return rekordBergauf; }
float neigungRekordBergab() { return rekordBergab; }

// Rückgabe: "bergauf", "bergab" oder "gerade" (bei unter 0,5°)
const char* neigungRichtung(float winkel) {
  if (isnan(winkel)) return "";
  if (winkel >= 0.5) return "bergauf";
  if (winkel <= -0.5) return "bergab";
  return "gerade";
}

// Rückgabe: "rechts", "links" oder "gerade" (bei unter 0,5°)
const char* seiteRichtung(float winkel) {
  if (isnan(winkel)) return "";
  if (winkel >= 0.5) return "rechts";
  if (winkel <= -0.5) return "links";
  return "gerade";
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

  byte rohX = Wire.read();
  byte rohY = Wire.read();
  byte rohZ = Wire.read();

  // Bit 6 gesetzt = der Sensor schreibt gerade einen neuen Wert -> diesen Messwert verwerfen
  if ((rohX | rohY | rohZ) & 0x40) return false;

  x = mmaZahl(rohX);
  y = mmaZahl(rohY);
  z = mmaZahl(rohZ);
  return true;
}

// Die unteren 6 Bit sind eine Zahl von -32 bis 31 (21 entspricht der Erdanziehung 1 g)
int mmaZahl(byte roh) {
  int wert = roh & 0x3F;
  if (wert >= 32) wert -= 64;
  return wert;
}
