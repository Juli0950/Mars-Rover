/*
  Echtzeituhr (RTC) – gemeinsamer Teil
  Benötigt die Bibliothek "RTClib" von Adafruit.

  Modul "Tiny RTC" mit dem Chip DS1307. Steht auf eurem Chip DS3231, unten
  "RTC_DS1307" durch "RTC_DS3231" ersetzen.
  Anschluss (5er-Leiste): VCC -> 5V, GND -> GND, SDA -> A4, SCL -> A5, DS bleibt frei

  Die Uhr läuft dank Knopfzelle weiter, auch wenn der Arduino aus ist. Ist sie noch nie
  gestellt worden, stellt sie sich beim Start auf die Uhrzeit, zu der der Code kompiliert
  wurde (also die Uhrzeit des Laptops beim Hochladen).
*/
#include <RTClib.h>

// true = Uhr beim nächsten Start neu stellen (z. B. bei der Zeitumstellung).
// Danach wieder auf false setzen und nochmal hochladen!
const bool UHR_STELLEN = false;

RTC_DS1307 rtc;
bool uhrVorhanden = false;

void uhrSetup() {
  if (!rtc.begin()) {
    Serial.println(F("Uhr nicht gefunden"));
    return;
  }
  uhrVorhanden = true;
  if (UHR_STELLEN || rtc.now().year() < 2025) {  // Jahr unsinnig = Uhr wurde nie gestellt
    rtc.adjust(DateTime(F(__DATE__), F(__TIME__)));
  }
}

// Schreibt Datum und Uhrzeit in "ziel", z. B. "2026-12-07 14:30:05" (mindestens 20 Zeichen Platz).
// Rückgabe: false, wenn die Uhr fehlt (dann steht in "ziel" FEHLER)
bool uhrZeitstempel(char* ziel) {
  if (!uhrVorhanden) {
    strcpy(ziel, "FEHLER");
    return false;
  }
  DateTime jetzt = rtc.now();
  snprintf(ziel, 20, "%04d-%02d-%02d %02d:%02d:%02d", jetzt.year(), jetzt.month(), jetzt.day(),
           jetzt.hour(), jetzt.minute(), jetzt.second());
  return true;
}
