/*
  Speicherung auf der SD-Karte als CSV-Datei – gemeinsamer Teil
  Die SD-Bibliothek ist in der Arduino IDE schon enthalten.

  Modul HW-125: GND -> GND, VCC -> 5V, MISO -> D12, MOSI -> D11, SCK -> D13, CS -> D10
  Die Micro-SD-Karte vorher am PC als FAT32 formatieren und vor dem Einschalten einstecken.

  Datenformat nach Vorgabe (ohne die Spalten CO2, Magnetfeld und Farbe):
    1. Zeile: Namen des Teams
    2. Zeile: Spaltenüberschriften
    danach jede Sekunde eine Zeile, z. B.  2026-12-07 14:30:05,12,22,300,45,12,-3,12
    Fällt ein Sensor aus, steht in seiner Spalte FEHLER.
*/
#include <SD.h>

const int SD_CS_PIN = 10;
const char DATEINAME[] = "MESSUNG.CSV";  // höchstens 8 Zeichen vor dem Punkt

bool sdOk = false;

void speicherSetup() {
  if (SD.begin(SD_CS_PIN)) {
    bool neueDatei = !SD.exists(DATEINAME);
    File datei = SD.open(DATEINAME, FILE_WRITE);  // FILE_WRITE schreibt hinten an
    if (datei) {
      if (neueDatei) kopfzeilenSchreiben(datei);
      datei.close();
      sdOk = true;
    }
  }
  if (!sdOk) Serial.println(F("SD-Karte nicht gefunden"));
  kopfzeilenSchreiben(Serial);  // die Kopfzeilen auch im seriellen Monitor zeigen
}

// "ziel" ist entweder die Datei oder der serielle Monitor
void kopfzeilenSchreiben(Print& ziel) {
  ziel.println(F("\"Robin, Felix, Julian\""));
  ziel.println(F("Zeitstempel,Zeit (in s),Temperatur (in °C),Lichtintensität (in Lux),"
                 "Luftfeuchte (in %rF),Neigung X-Achse (in °),Neigung Y-Achse (in °),"
                 "Neigung Z-Achse (in °)"));
}

// Baut eine CSV-Zeile und schreibt sie auf die SD-Karte und in den seriellen Monitor
void messwerteSpeichern(float temperatur, float lux, float feuchtigkeit) {
  char zeile[80];
  uhrZeitstempel(zeile);
  wertAnhaengen(zeile, millis() / 1000);
  wertAnhaengen(zeile, temperatur);
  wertAnhaengen(zeile, lux);
  wertAnhaengen(zeile, feuchtigkeit);
  wertAnhaengen(zeile, neigungX());
  wertAnhaengen(zeile, neigungY());
  wertAnhaengen(zeile, neigungZ());

  Serial.println(zeile);
  File datei = SD.open(DATEINAME, FILE_WRITE);
  sdOk = datei;  // true, wenn die Datei geöffnet werden konnte
  if (datei) {
    datei.println(zeile);
    datei.close();  // erst beim Schließen ist alles sicher auf der Karte
  }
}

// Hängt ein Komma und den gerundeten Wert an "zeile" an (bei einem Fehler: FEHLER)
void wertAnhaengen(char* zeile, float wert) {
  strcat(zeile, ",");
  if (isnan(wert)) {
    strcat(zeile, "FEHLER");
  } else {
    ltoa(lround(wert), zeile + strlen(zeile), 10);
  }
}

// Rückgabe: true, wenn das letzte Speichern geklappt hat
bool speicherOk() {
  return sdOk;
}
