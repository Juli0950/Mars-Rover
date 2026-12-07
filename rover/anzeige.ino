/*
  LCD-Display 20x4 (Sunstar 2004A) mit I2C-Modul – gemeinsamer Teil
  Benötigt die Bibliothek "hd44780" von Bill Perry. Sie findet die I2C-Adresse selbst.
  Anschluss: GND -> GND, VCC -> 5V, SDA -> A4, SCL -> A5

  +--------------------+
  |Temp:22°C Feucht:45%|
  |Helligkeit: 300 lx  |
  |X:+12° Y: -3° Z: 12°|   Neigung X, Y und Z (siehe neigung.ino)
  |14:30:05  SD: ok    |   Uhrzeit und ob das Speichern klappt
  +--------------------+
  Fällt ein Sensor aus, steht in seiner Zeile FEHLER.
  Nach dem Kalibrieren steht unten 3 Sekunden lang "Kalibriert!".
*/
#include <Wire.h>
#include <hd44780.h>
#include <hd44780ioClass/hd44780_I2Cexp.h>

const unsigned long ANZEIGE_INTERVALL_MS = 250;  // so oft wird das Display neu beschrieben
const byte GRAD = 0xDF;                          // Grad-Zeichen ° im Display

hd44780_I2Cexp lcd;
bool lcdVorhanden = false;
unsigned long letzteAnzeige = 0;

void anzeigeSetup() {
  Wire.begin();
  if (lcd.begin(20, 4) != 0) {  // 0 = Display gefunden
    Serial.println(F("LCD nicht gefunden"));
    return;
  }
  lcdVorhanden = true;
  lcd.backlight();
}

// Bei jedem loop()-Durchlauf aufrufen, die Funktion entscheidet selbst, wann sie zeichnet
void anzeigeUpdate(float temperatur, float feuchtigkeit, float lux) {
  if (!lcdVorhanden || millis() - letzteAnzeige < ANZEIGE_INTERVALL_MS) return;
  letzteAnzeige = millis();
  char text[21];  // 20 Zeichen pro Zeile + Endzeichen

  if (isnan(temperatur) || isnan(feuchtigkeit)) {
    strcpy(text, "Temp/Feucht: FEHLER");
  } else {
    snprintf(text, sizeof(text), "Temp:%d%cC Feucht:%d%%",
             (int)round(temperatur), GRAD, (int)round(feuchtigkeit));
  }
  zeileSchreiben(0, text);

  if (isnan(lux)) {
    strcpy(text, "Helligkeit: FEHLER");
  } else {
    snprintf(text, sizeof(text), "Helligkeit: %ld lx", lround(lux));
  }
  zeileSchreiben(1, text);

  if (isnan(neigungX())) {
    strcpy(text, "Neigung: FEHLER");
  } else {
    snprintf(text, sizeof(text), "X:%+3d%c Y:%+3d%c Z:%3d%c",
             (int)round(neigungX()), GRAD, (int)round(neigungY()), GRAD, (int)round(neigungZ()), GRAD);
  }
  zeileSchreiben(2, text);

  if (neigungGeradeKalibriert()) {
    strcpy(text, "Kalibriert!");
  } else {
    char zeit[20];
    bool uhrOk = uhrZeitstempel(zeit);  // "2026-12-07 14:30:05", die Uhrzeit beginnt bei Zeichen 11
    snprintf(text, sizeof(text), "%s  SD: %s", uhrOk ? zeit + 11 : "--:--:--", speicherOk() ? "ok" : "FEHLER");
  }
  zeileSchreiben(3, text);
}

// Schreibt eine Zeile und füllt den Rest mit Leerzeichen (löscht alte Zeichen, ohne zu flackern)
void zeileSchreiben(int zeile, const char* text) {
  lcd.setCursor(0, zeile);
  lcd.print(text);
  for (int i = strlen(text); i < 20; i++) lcd.print(' ');
}
