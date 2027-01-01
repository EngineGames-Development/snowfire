<div align="center">

# ❄️ snowfire 🔥

**Schnee, Kaminfeuer und Silvester-Feuerwerk in deinem Terminal.**

[🇬🇧 Read in English](README.md)

![Countdown bis Mitternacht mit Feuerwerk über der Stadt](docs/silvester.gif)

</div>

Eine einzige Python-Datei, reines ASCII, keine Zusatzpakete. Lass es einfach laufen,
dann macht der Autopilot die Show. Oder **scrolle: Je schneller es läuft, desto mehr
passiert.**

## Installieren

**Linux und macOS:**

```sh
curl -fsSL https://raw.githubusercontent.com/EngineGames-Development/snowfire/main/install.sh | sh
```

**Windows** (PowerShell):

```powershell
irm https://raw.githubusercontent.com/EngineGames-Development/snowfire/main/install.ps1 | iex
```

Danach einfach `snowfire` eintippen. Du brauchst Python ab Version 3.10.

Der Installer legt snowfire in `~/.local/bin` ab und trägt den Ordner in den `PATH` ein,
falls er dort fehlt. Admin-Rechte braucht er nicht. Zum Aktualisieren den Befehl noch
einmal ausführen, zum Entfernen die `snowfire`-Dateien in dem Ordner löschen.

<details>
<summary><b>Lieber mit einem Paketmanager</b> (apt, Arch, Homebrew, Scoop, pipx)</summary>

**Debian ab 12 und Ubuntu ab 22.04:** einmal die signierte Paketquelle hinzufügen,
danach kommen neue Versionen mit dem normalen `apt upgrade`:

```sh
sudo curl -fsSLo /usr/share/keyrings/snowfire.gpg https://raw.githubusercontent.com/EngineGames-Development/snowfire/apt/snowfire.gpg
echo "deb [signed-by=/usr/share/keyrings/snowfire.gpg] https://raw.githubusercontent.com/EngineGames-Development/snowfire/apt ./" | sudo tee /etc/apt/sources.list.d/snowfire.list
sudo apt update
sudo apt install snowfire
```

Für das **Arch-Paket, Homebrew, Scoop und pipx** stehen die Befehle in der
[englischen README](README.md#install).

</details>

## Die Szenen

**❄️ Schnee:** Ein Dorf im Schnee mit Tieren, Schlitten, Zug und Ufo. Der Himmel folgt
deiner Uhrzeit, der Mond zeigt die **echte heutige Mondphase**, und manchmal gibt es
Nordlicht.

![Verschneites Dorf mit Nordlicht](docs/snow.gif)

**🔥 Kamin:** Die Katze schläft am Feuer, bis eine Maus auftaucht. Bei hohem Tempo kommt
der Weihnachtsmann durch den Schornstein.

![Kamin mit Katze und Maus](docs/fire.gif)

**🎆 Silvester:** Feuerwerk mit aktuellem Jahr und Uhrzeit, Countdown am 31. Dezember und
großem Finale um Mitternacht. Die Drohnen schreiben auch deinen eigenen Text:

```sh
python snowfire.py silvester --message "Hallo Mia"
```

![Drohnen schreiben HALLO GITHUB](docs/drones.gif)

## Tasten

| Taste | Wirkung |
|---|---|
| Mausrad, `↑` `↓` | Schneller / langsamer (x0.25 bis x8) |
| `←` `→` | Wind |
| `1` `2` `3` | Schnee, Kamin, Silvester |
| `a` | Autopilot an / aus |
| `t` | Tageszeit in der Schneeszene |
| `n` | Countdown ausprobieren |
| `Leertaste` `h` `q` | Pause, Hilfe, Beenden |

Der Autopilot wechselt alle 45 Sekunden die Szene und verändert das Tempo. Wenn du
selbst steuerst, wartet er 30 Sekunden. Am 31. Dezember schaltet er ab 23:55 Uhr von
selbst zum Feuerwerk.

Alles Weitere steht in der [englischen README](README.md).

## Blinkende Lichter

Das Feuerwerk flackert und blitzt, bei hohem Tempo noch mehr. Wenn du empfindlich auf
Lichtblitze reagierst, nimm lieber Schnee oder Kamin: `snowfire snow --no-auto --speed 0.5`

## Datenschutz

snowfire sammelt keine Daten, baut keine Internetverbindung auf und schreibt keine
Dateien. Es liest nur die Uhr deines Computers. Downloads und Updates kommen von GitHub,
dort gilt die Datenschutzerklärung von GitHub.

## Lizenz

[MIT](LICENSE). Inspiriert von asciiquarium von Kirk Baucom, aber ein unabhängiges
Projekt ohne dessen Code oder Figuren. Weitere Hinweise stehen in der
[englischen README](README.md#license-and-credits).
