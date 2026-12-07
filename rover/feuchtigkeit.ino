/*
  Temperatur und Luftfeuchte mit dem DHT11
  Fachverantwortlich: Robin

  Benötigt die "DHT sensor library" von Adafruit (dazu "Adafruit Unified Sensor").
  Anschluss: DATA -> D4, + -> 5V, - -> GND

  Der DHT11 liefert höchstens alle 2 Sekunden einen neuen Wert. Fragt man öfter,
  gibt die Bibliothek den letzten Wert noch einmal zurück.
*/
#include <DHT.h>

const int FEUCHTIGKEIT_PIN = 4;

DHT dhtSensor(FEUCHTIGKEIT_PIN, DHT11);

void feuchtigkeitSetup() {
  dhtSensor.begin();
}

// Rückgabe: Temperatur in °C, oder NAN bei einem Fehler (z. B. Sensor abgesteckt)
float temperaturMessen() {
  return dhtSensor.readTemperature();
}

// Rückgabe: Luftfeuchte in % (relative Feuchte), oder NAN bei einem Fehler
float feuchtigkeitMessen() {
  return dhtSensor.readHumidity();
}
