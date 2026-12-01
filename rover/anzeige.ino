/*
  LCD-Display 20x4 (Sunstar 2004A) mit I2C-Modul – zeigt alle Messwerte live an
  ==============================================================================
  Benötigt die Bibliothek "hd44780" von Bill Perry. Die findet die I2C-Adresse
  des Displays automatisch (egal ob 0x27, 0x3F, ...).

  Verkabelung (Arduino Uno): GND -> GND, VCC -> 5V, SDA -> SDA (oder A4), SCL -> SCL (oder A5)
  Ist beim Start kein Display angeschlossen, läuft der Rover trotzdem normal weiter.

  Zwei Anzeige-Arten (unten bei BALKENANZEIGE umschalten):

  Balkenanzeige (true)            Nur Werte (false)
  +--------------------+          +--------------------+
  |Temp:22°C Feucht:45%|          |Temp:22°C Feucht:45%|
  |Hell:  300lx ###    |          |Helligkeit: 300 lx  |
  |Bergauf: 12° ##     |          |Neigung: 12° bergauf|
  |Seite li: 3° #      |          |Seitlich: 3° links  |
  +--------------------+          +--------------------+

  Die erste Zeile wechselt alle 3 Sekunden mit dem steilsten Hang seit dem Einschalten:
  "Max: 24° auf,  9° ab"  (abschalten: REKORD_ANZEIGEN in rover.ino)
  Bei Kippgefahr blinkt dort "!! KIPPGEFAHR !!"  (abschalten: KIPPWARNUNG in rover.ino)
*/
#include <Wire.h>
#include <hd44780.h>
#include <hd44780ioClass/hd44780_I2Cexp.h>

// ---------- Einstellungen ----------
// true  = Werte mit Balken, die live mitwachsen
// false = nur die Werte als Text
const bool BALKENANZEIGE = true;

const unsigned long ANZEIGE_INTERVALL_MS = 250;  // so oft wird das Display neu beschrieben

// Höchstwerte = Balken ganz voll
const float LUX_BALKEN_MAX = 100000; // Lux (pralle Sonne). Der Helligkeits-Balken ist logarithmisch,
                                     // sonst wäre er bei Zimmerlicht (ca. 300 lx) fast leer.
const float WINKEL_BALKEN_MAX = 45;  // Grad

// ---------- Display ----------
const int SPALTEN = 20;
const int ZEILEN = 4;
const int BALKEN_LAENGE = 7;  // Kästchen pro Balken (jedes Kästchen hat 5 Pixel-Spalten)

const byte VOLL = 255;    // volles Kästchen (im Display eingebaut)
const byte GRAD = 0xDF;   // Grad-Zeichen ° (im Display eingebaut)

hd44780_I2Cexp lcd;  // findet Adresse und Anschlussbelegung des Displays selbst
bool lcdVorhanden = false;
unsigned long letzteAnzeige = 0;

// Eigene Zeichen für die Balken-Enden: 1 bis 4 Pixel-Spalten gefüllt (5 = volles Kästchen)
byte BALKEN_ZEICHEN[4][8] = {
  {0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b10000},
  {0b11000, 0b11000, 0b11000, 0b11000, 0b11000, 0b11000, 0b11000, 0b11000},
  {0b11100, 0b11100, 0b11100, 0b11100, 0b11100, 0b11100, 0b11100, 0b11100},
  {0b11110, 0b11110, 0b11110, 0b11110, 0b11110, 0b11110, 0b11110, 0b11110},
};

// ---------- Hauptfunktionen ----------

void anzeigeSetup() {
  Wire.begin();
  if (lcd.begin(SPALTEN, ZEILEN) != 0) {  // 0 = Display gefunden
    Serial.println("Kein LCD gefunden - Werte nur im seriellen Monitor");
    return;
  }
  lcdVorhanden = true;
  lcd.backlight();
  for (byte i = 0; i < 4; i++) {
    lcd.createChar(i, BALKEN_ZEICHEN[i]);
  }
  lcd.clear();
  Serial.println("LCD gefunden");
}

// Zeigt die Werte an. Einfach bei jedem loop()-Durchlauf aufrufen:
// Die Funktion entscheidet selbst, wann das Display neu beschrieben wird.
void anzeigeUpdate(float feuchtigkeit, float temperatur, float lux, float neigung, float seite, bool kippgefahr) {
  if (!lcdVorhanden) return;
  if (millis() - letzteAnzeige < ANZEIGE_INTERVALL_MS) return;
  letzteAnzeige = millis();

  ersteZeileSchreiben(feuchtigkeit, temperatur, kippgefahr, !isnan(neigung));

  if (BALKENANZEIGE) {
    balkenAnzeigen(lux, neigung, seite);
  } else {
    werteAnzeigen(lux, neigung, seite);
  }
}

// Zeile 1: Temperatur und Feuchtigkeit, im Wechsel mit dem Rekord, bei Kippgefahr blinkt eine Warnung
void ersteZeileSchreiben(float feuchtigkeit, float temperatur, bool kippgefahr, bool neigungBekannt) {
  char text[SPALTEN + 3];  // 2 Zeichen Reserve, falls ein Wert dreistellig ist (z. B. 100 %)
  unsigned long jetzt = millis();

  if (kippgefahr && (jetzt / 500) % 2 == 0) {
    strcpy(text, "  !! KIPPGEFAHR !!  ");
  } else if (!kippgefahr && REKORD_ANZEIGEN && neigungBekannt && (jetzt / 3000) % 2 == 1) {
    snprintf(text, sizeof(text), "Max: %2d%c auf, %2d%c ab",
             (int)round(neigungRekordBergauf()), (char)GRAD,
             (int)round(neigungRekordBergab()), (char)GRAD);
  } else {
    char temp[4], feucht[4];
    zahlText(temp, temperatur);
    zahlText(feucht, feuchtigkeit);
    snprintf(text, sizeof(text), "Temp:%s%cC Feucht:%s%%", temp, (char)GRAD, feucht);
  }
  text[SPALTEN] = '\0';  // nie mehr als 20 Zeichen, sonst würde der Rest in Zeile 3 landen
  zeileSchreiben(0, text);
}

// ---------- Balkenanzeige ----------

void balkenAnzeigen(float lux, float neigung, float seite) {
  char text[SPALTEN + 1];
  char zahl[4];  // höchstens 3 Zeichen, z. B. "100" oder "--"

  // Jede Zeile: 13 Zeichen Text, dann 7 Kästchen Balken = 20 Zeichen
  snprintf(text, sizeof(text), "Hell:%5ldlx ", (long)(lux + 0.5));
  lcd.setCursor(0, 1);
  lcd.print(text);
  // logarithmisch: 1 lx, 10 lx, 100 lx, 1000 lx, ... wachsen jeweils um gleich viel
  balkenSchreiben(log10(lux + 1), log10(LUX_BALKEN_MAX + 1));

  // Neigung: Die Beschriftung zeigt die Richtung, der Balken wie steil (voll = 45°)
  const char* beschriftung = "Neigung:";
  if (neigung >= 0.5) beschriftung = "Bergauf:";
  if (neigung <= -0.5) beschriftung = "Bergab:";
  zahlText(zahl, fabs(neigung));
  snprintf(text, sizeof(text), "%-8s%3s%c ", beschriftung, zahl, (char)GRAD);
  lcd.setCursor(0, 2);
  lcd.print(text);
  balkenSchreiben(fabs(neigung), WINKEL_BALKEN_MAX);

  beschriftung = "Seitlich:";
  if (seite >= 0.5) beschriftung = "Seite re:";
  if (seite <= -0.5) beschriftung = "Seite li:";
  zahlText(zahl, fabs(seite));
  snprintf(text, sizeof(text), "%-9s%2s%c ", beschriftung, zahl, (char)GRAD);
  lcd.setCursor(0, 3);
  lcd.print(text);
  balkenSchreiben(fabs(seite), WINKEL_BALKEN_MAX);
}

// Schreibt einen Balken aus BALKEN_LAENGE Kästchen an die aktuelle Position.
// Jedes Kästchen hat 5 Pixel-Spalten, so wächst der Balken in feinen Schritten.
void balkenSchreiben(float wert, float maximum) {
  int pixel = 0;
  if (!isnan(wert)) {
    pixel = constrain((int)round(wert / maximum * BALKEN_LAENGE * 5), 0, BALKEN_LAENGE * 5);
  }

  for (int i = 0; i < BALKEN_LAENGE; i++) {
    int rest = pixel - i * 5;  // so viele Pixel-Spalten fallen in dieses Kästchen
    if (rest >= 5) {
      lcd.write(VOLL);
    } else if (rest <= 0) {
      lcd.write((byte)' ');
    } else {
      lcd.write((byte)(rest - 1));  // eigenes Zeichen 0-3 = 1-4 Spalten gefüllt
    }
  }
}

// ---------- Nur Werte ----------

void werteAnzeigen(float lux, float neigung, float seite) {
  char text[SPALTEN + 1];
  char zahl[4];  // höchstens 3 Zeichen, z. B. "100" oder "--"

  snprintf(text, sizeof(text), "Helligkeit: %ld lx", (long)(lux + 0.5));
  zeileSchreiben(1, text);

  zahlText(zahl, fabs(neigung));
  snprintf(text, sizeof(text), "Neigung: %s%c %s", zahl, (char)GRAD, neigungRichtung(neigung));
  zeileSchreiben(2, text);

  zahlText(zahl, fabs(seite));
  snprintf(text, sizeof(text), "Seitlich: %s%c %s", zahl, (char)GRAD, seiteRichtung(seite));
  zeileSchreiben(3, text);
}

// Schreibt eine Zeile und füllt den Rest mit Leerzeichen (löscht alte Zeichen, ohne zu flackern)
void zeileSchreiben(int zeile, const char* text) {
  lcd.setCursor(0, zeile);
  lcd.print(text);
  for (int i = strlen(text); i < SPALTEN; i++) lcd.print(' ');
}

// ---------- Hilfsfunktion ----------

// Schreibt einen Messwert als gerundete ganze Zahl in "ziel" (bei Lesefehler "--")
void zahlText(char* ziel, float wert) {
  if (isnan(wert)) {
    strcpy(ziel, "--");
  } else {
    snprintf(ziel, 4, "%d", (int)round(wert));
  }
}
