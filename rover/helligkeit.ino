/*
  Helligkeit in Lux mit selbst gebautem Spannungsteiler
  Fachverantwortlich: Felix

  Schaltung:  5V ── Fotowiderstand (LDR) ──┬── A3
                                           └── 10-kΩ-Widerstand ── GND

  Mehr Licht -> der LDR hat weniger Widerstand -> die Spannung an A3 steigt.

  Rechnung:
    Spannungsteiler:  U_A3 = 5 V · R_fest / (R_LDR + R_fest)
    umgestellt:       R_LDR = R_fest · (5 V - U_A3) / U_A3 = R_fest · (1023 - Messwert) / Messwert
    Kennlinie LDR:    Lux = 10 · (R10 / R_LDR)^(1 / Gamma)
                      (R10 = Widerstand bei 10 Lux, Gamma = Steilheit, beides aus dem Datenblatt)

  Ein LDR ist kein genaues Messgerät. Mit LUX_KORREKTUR wird er an ein Lux-Messgerät
  oder eine Lux-App angeglichen (Kalibrierung).
*/

const int HELLIGKEIT_PIN = A3;

const float VORWIDERSTAND = 10000;  // fester Widerstand im Spannungsteiler in Ohm
const float LDR_R10 = 15000;        // Widerstand des LDR bei 10 Lux in Ohm (GL5528: 10 bis 20 kΩ)
const float LDR_GAMMA = 0.6;        // Steilheit der LDR-Kennlinie (GL5528: ca. 0,6)
const float LUX_KORREKTUR = 1.0;    // Rover zeigt 200 lx, Messgerät 300 lx -> 1.5 eintragen

// Mittelwert aus 10 Messungen im Abstand von 2 ms, also über 20 ms verteilt.
// Begründung: Lampen flackern 100-mal pro Sekunde (alle 10 ms). Über 20 ms gemittelt
// fällt das Flackern heraus, und die Messung dauert trotzdem nur kurz.
const int ANZAHL_MESSUNGEN = 10;

// Rückgabe: Helligkeit in Lux, oder NAN bei einem Fehler
float helligkeitMessen() {
  long summe = 0;
  for (int i = 0; i < ANZAHL_MESSUNGEN; i++) {
    summe += analogRead(HELLIGKEIT_PIN);
    delay(2);
  }
  float messwert = (float)summe / ANZAHL_MESSUNGEN;

  // Fehlererkennung: Ganz unten (fast 0 V) fehlt der LDR, ganz oben (fast 5 V) der Widerstand
  if (messwert < 3 || messwert > 1020) return NAN;

  float ldr = VORWIDERSTAND * (1023 - messwert) / messwert;
  float lux = 10 * pow(LDR_R10 / ldr, 1 / LDR_GAMMA) * LUX_KORREKTUR;
  if (lux > 99999) lux = 99999;  // mehr passt nicht aufs Display (pralle Sonne hat ca. 100000 lx)
  return lux;
}
