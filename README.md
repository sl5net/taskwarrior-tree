# TaskTree – Tree & Outliner TUI for Taskwarrior

Eine schnelle, rein tastaturgesteuerte Baum-Oberfläche für **Taskwarrior 3.x** (gebaut mit Python & Textual).

## Features
- **Echte Gruppen-Hierarchie:** verschachtelte Projekte (`Ideen.App.Login`) auf- und zuklappen
- **Fortschrittsanzeige:** automatischer Zähler und Prozentwert (`[2/5 · 40%]`) pro Gruppe und Untergruppe
- **Kaskaden-Abhaken:** eine ganze Gruppe (inkl. Untergruppen) auf einmal erledigen oder wieder öffnen
- **Freie + Prioritäts-Sortierung:** manuelles Verschieben innerhalb einer Gruppe (`Strg + ↑/↓`) oder per Tastendruck zurück auf Priorität (`H → M → L`)
- **Popup-Editor:** Aufgaben direkt bearbeiten, ohne in `vi`/`nano` festzustecken

## Tastenkürzel
| Taste | Aktion |
|---|---|
| `↑` / `↓` / `Bild↑` / `Bild↓` | Navigieren |
| `→` / `←` | Auf- / Zuklappen bzw. zum Eltern-Ordner |
| `Leertaste` | Aufgabe abhaken / Gruppe komplett abhaken |
| `Enter` | Aufgabe bearbeiten / Gruppe umbenennen |
| `a` | Neue Aufgabe in aktueller Gruppe anlegen |
| `Tab` | Aufgabe/Gruppe in Gruppe einordnen (oder neue anlegen) |
| `Shift + Tab` | Eine Ebene herausgruppieren |
| `Strg + ↑` / `Strg + ↓` (oder `Shift + K`/`J`) | Aufgabe innerhalb der Gruppe hoch-/runterschieben |
| `s` | Gruppe wieder nach Priorität (`H/M/L`) sortieren |
| `x` | Löschen (mit Rückfrage) |
| `v` | Erledigte Aufgaben ein-/ausblenden |
| `c` | Alle Gruppen auf-/zuklappen |
| `r` | Neu laden |
| `q` | Beenden |

> **Tipp – Text aus der Liste kopieren:**  
> Um sichtbare Einträge ohne Screenshot zu kopieren, `Shift` gedrückt halten, den Text mit der Maus markieren und **ohne `Shift` loszulassen** per Rechtsklick → *Kopieren* in die Zwischenablage übernehmen (umgeht die Maus-Erfassung der TUI; unter macOS/anderen Terminals kann die Umgehungstaste abweichen).

## Voraussetzungen & Installation (Manjaro / Linux)
- **Taskwarrior 3.x** (`task` im `PATH` oder `~/.local/bin/task`)
- **Python 3.10+**

> **Hinweis zu Build-Zeit & Speicherplatz:**  
> Falls Taskwarrior 3.x selbst aus den Quellen gebaut wird, dauert das je nach CPU ca. 2 Minuten; das fertige `task`-Binary belegt ca. 50 MB (plus ggf. Rust-Toolchain/Cache während des Builds). `tasktree` selbst benötigt nur Python + `textual`.

