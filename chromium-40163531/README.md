# Bildtakt für Chromium 40163531

Mit diesem Offline-Test lässt sich prüfen, ob eine flüssige JavaScript-Zeitreihe mit den tatsächlich sichtbaren Bildern übereinstimmt. Er ist ein eigenständiges Diagnosewerkzeug für [Chromium 40163531](https://issues.chromium.org/issues/40163531). Ein Fehler im Chromium-Quellcode wurde damit bisher weder nachgewiesen noch behoben.

**Status** · Unabhängiger Test mit Unterstützung von OpenAI Codex. Es liegt bisher keine bestätigte Reproduktion auf einem physischen Bildschirm vor. Die Protokolle enthalten Messungen aus einer Chromium Headless Shell und Tests mit synthetischen Videodaten.

[HTML-Datei herunterladen](https://raw.githubusercontent.com/DerPoser/DerPoser.github.io/main/chromium-40163531/index.html) · [Videoauswertung](./optical.py) · [Testprotokolle](./evidence/)

## English overview

This independent diagnostic for [Chromium issue 40163531](https://issues.chromium.org/issues/40163531) draws the frame number on the same surface as moving stripes. It compares WebGL 2 and Canvas 2D. Open the downloaded `index.html` in a stable browser, select the actual fixed display refresh rate, and save one JSON file per run. Use an external camera at three or more times the display rate to check what reached the screen. The page never opens the camera or uploads results.

Run `optical.py` with the matching recording and JSON trace. Pass the entire marker strip as x, y, width and height in unrotated video pixels. Recordings must be constant-rate and retain their original speed. See the command below. Callback gaps alone cannot establish visible stutter. Headless checks and synthetic video tests passed. Physical reproduction and a Chromium fix remain unconfirmed. OpenAI Codex assisted with development and testing.

## Messung am Bildschirm

1. Die [Datei index.html](./index.html) herunterladen und lokal im stabilen Chrome ohne besondere Startoptionen öffnen. Es ist kein Server erforderlich. Browser-Version, Betriebssystem, GPU, Bildwiederholrate, Energiemodus und Anzeigeverbindung separat notieren.
2. Auf einem Bildschirm mit fest eingestellten 60 Hz dieselbe Frequenz auswählen. Die Auswahl ändert nur die Auswertung. Bei variabler Bildwiederholfrequenz ist eine Beurteilung anhand einer festen Sollzeit unsicher.
3. Zuerst WebGL 2 wählen. Für eine optische Messung die gesamte obere Leiste mit einer externen Kamera gerade und scharf erfassen. Bei 60 Hz mit mindestens 180, möglichst 240 Bildern pro Sekunde und kurzer Belichtungszeit aufnehmen. Die Kamera auf die Leiste begrenzen. Keine privaten Bildschirmbereiche filmen. Die Kameraaufnahme muss in Echtzeit mit der ursprünglichen Bildrate vorliegen.
4. Messung starten. Zwei Sekunden Vorlauf bleiben unbewertet. Tab im Vordergrund lassen, Größe und Zoom beibehalten. Die Leiste über den Streifen kodiert pro Bild eine Nummer. Nach Ablauf die JSON-Datei speichern. Video und JSON nachvollziehbar paarweise benennen.
5. Mit Canvas 2D wiederholen. Mindestens drei Vergleichspaare unter denselben Bedingungen liefern eine bessere Ausgangsbasis als ein einzelner Durchlauf. Reihenfolge zwischen Paaren wechseln. Die Datei greift weder auf die Kamera noch auf das Netzwerk zu.

Die Testseite zeichnet vier gleichmäßig bewegte Streifen über zwei verschiedene Zeichenwege. Bewegung und Kennung landen in derselben Zeichenfläche. Diese reduzierte Szene bildet die zeitliche Fragestellung der ursprünglichen Meldung nach. Sie enthält keinen originalen MSDF-Ticker und testet kein eingebettetes Android WebView.

## Auswertung

Die Browserdatei enthält pro Bild die laufende Nummer, die relative Zeit von requestAnimationFrame und die tatsächlich gemessene Ankunftszeit des Callbacks. Beide Zeiten sind Millisekunden ab dem ersten rAF-Zeitstempel. Der Browser zählt Lücken oberhalb von 1,5 Bildperioden. Seine Daten allein zeigen, wie der Callback lief. Eine Kameraaufnahme kann zusätzlich zeigen, ob einzelne Nummern auf dem Bildschirm fehlen oder ungewöhnlich lange sichtbar bleiben.

Für den Videoabgleich werden Python ab 3.10, FFmpeg und FFprobe benötigt. Mit `--roi` die vier Zahlen für linke Kante, obere Kante, Breite und Höhe der gesamten Markierungsleiste im ungedrehten Video angeben. Der Bereich braucht mindestens 136 × 3 Pixel. Die Zahlen im folgenden Befehl entsprechen dem getesteten FFV1-Szenario und müssen zur Aufnahme passen.

```bash
python3 optical.py capture.mkv 40163531-webgl-60Hz.json --roi 33,19,340,12 --output report.json
```

| Ausgabe | Aussage |
| --- | --- |
| `no_events_observed` | Im auswertbaren Abschnitt gab es keine eindeutigen Sprünge oder langen Einzelbilder. |
| `events_observed` | Die Aufnahme zeigt mindestens einen Sprung oder ein langes Einzelbild. Die Ursache bleibt offen. |
| `inconclusive` | Der Abschnitt ist nur eingeschränkt auswertbar. Details stehen in `uncertain`. |
| `trace_regular` | Für den jeweiligen Übergang lagen beide Browserabstände zwischen 75 und 125 Prozent der Sollzeit. |
| Rückgabewert 2 | Die Eingabe ist ungültig oder die Zeitbasis ist ungeeignet. |

Das erste und letzte sichtbare Bild können angeschnitten sein und werden zeitlich nicht gewertet. Wenn eine Bildnummer auf N Kamerabildern erscheint, liegt ihre Dauer bei idealer Abtastung zwischen N−1 und N+1 Kameraabständen. Erst wenn die Untergrenze mehr als 125 Prozent einer Bildschirmperiode beträgt, meldet das Skript einen langen Halt. Die Ausgabe trennt Auslassungen und Haltezeiten. Ein Ereignis kann beides enthalten. Kamera-Interpolation, doppelte Kamerabilder, falsche Bildraten, unpassende Dateipaare und Rolling Shutter können irreführen. Das Werkzeug ordnet die Ursache keiner Browserkomponente zu.

## Reproduzierbarer Build

Die Quelltexte liegen in `src/`. Die Testseite benötigt zur Laufzeit keine Abhängigkeiten. Für die automatisierten Prüfungen kamen Node.js 24.24.0, Python 3.12.16, FFmpeg 7.1.6 und Chromium Headless Shell 158.0.8127.0 aus @sparticuz/chromium 158.0.1 zum Einsatz.

```bash
python3 build.py
cmp index.html dist/Bildtakt-40163531.html
node --test tests/core.test.js
python3 -B -m unittest -v test_optical
python3 -B browser_test.py "$(command -v chrome-headless-shell)"
```

Der letzte Befehl erwartet die ausführbare Chromium Headless Shell mit WebGL 2. Die Tests bauen eine eigene lokale Testseite mit automatischen Bildprüfungen. Diese Prüfungen sind aus der normalen Messdatei ausgeschlossen. Die Prüfprotokolle liegen in `evidence/`.

Die beiden Browserprotokolle zeigen die Streuung von Zeitlücken zwischen getrennten Durchläufen. `browser.json` stammt aus der Entwicklung, `browser-publication.json` aus der abschließenden Prüfung. In beiden Durchläufen wurden je 22 Bildkennungen ausgelesen und sechs Streifenpositionen geprüft. Die vier künstlich zusammengesetzten Bildfolgen pro Durchlauf prüfen die Auswertung bei gleichmäßigem Takt und absichtlich ausgelassenen Nummern.
