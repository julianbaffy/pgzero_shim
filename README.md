# pgzero_shim – PygameZero-Kompatibilitätslayer für pygbag

[pgzero_shim.py](pgzero_shim.py) bildet eine Teilmenge der PygameZero-API
(`pgzrun`) nach, damit Schülerprojekte fast unverändert mit
[pygbag](https://github.com/pygame-web/pygbag) in den Browser exportiert
werden können. `pgzrun` selbst ist nicht pygbag-kompatibel, da es eine
synchrone Game-Loop nutzt; der Shim treibt stattdessen eine `asyncio`-Loop.

## Verwendung

Statt:

```python
import pgzrun
...
pgzrun.go()
```

schreibt man:

```python
from pgzero_shim import Actor, screen, keyboard, keys, mouse, clock, go
...
go()
```

Die Einstiegsdatei sollte `main.py` heißen (pygbag-Konvention).

## Export mit pygbag

```
pip install pygbag
python3 -m pygbag --build <Projektordner>
```

`pygbag` erwartet den **Projektordner** (nicht `main.py`), der `main.py`,
`pgzero_shim.py`, `images/`, `fonts/` usw. enthält. Das erzeugt
`<Projektordner>/build/web/` mit `index.html`, `favicon.png` und
`<projektordner>.apk` (Ordnername in Kleinbuchstaben, enthält das gepackte
Spiel). Zum lokalen Testen ohne `--build` aufrufen; dann gibt `pygbag` eine
`http://localhost:8000`-URL aus.

Hinweise:
- `pygbag` packt alles im Projektordner ein. Daher vorher `.git`,
  `__pycache__`, `.DS_Store` und alte `build`-Ordner entfernen bzw. in einer
  bereinigten Kopie bauen.
- Beim ersten Build lädt `pygbag` das Template aus dem Internet
  (`build/web-cache`). Das fertige Spiel lädt die Python-Laufzeit im Browser
  ebenfalls von `pygame-web.github.io`; es braucht also Internet.
- Im Browser muss man einmal ins Spielfenster klicken, damit es startet und
  Tastatureingaben ankommen.

## Umbau eines Schülerprojekts (Checkliste)

1. Bereinigte Kopie des Projekts anlegen und `pgzero_shim.py` hineinkopieren.
2. In der Einstiegsdatei `import pgzrun` ersetzen durch
   `from pgzero_shim import Actor, screen, keyboard, keys, mouse, clock, images, go`
   und `pgzrun.go()` durch `go()`. Die Einstiegsdatei muss `main.py` heißen.
   Fehlen `import pgzrun` / `pgzrun.go()` (in Mu läuft ein Spiel auch ohne),
   den Shim-Import oben und `go()` als letzte Zeile ergänzen.
   Im Browser ist das Dateisystem case-sensitiv: Bild-, Schrift- und
   Soundnamen im Code müssen exakt (inkl. Groß-/Kleinschreibung) zu den
   Dateien passen.
3. In allen weiteren Dateien `from pgzero.actor import Actor` (o. Ä.) durch
   `from pgzero_shim import Actor` ersetzen. Echte pgzero-Spiele nutzen
   `screen`, `keyboard`, `clock` usw. als implizite Builtins; mit dem Shim
   müssen sie in jeder Datei, die sie nutzt, explizit importiert werden.
4. Prüfen, ob nicht unterstützte Features genutzt werden (siehe unten) und
   diese ggf. minimal entschärfen (z. B. `sounds.x.play()` auskommentieren).
5. Bauen (`python3 -m pygbag --build <Projektordner>`) und im Browser testen.


## Umgesetzte Features

### Fenster/Konfiguration
WIDTH, HEIGHT, TITLE:
werden als normale Modul-Variablen im Hauptskript definiert und beim Aufruf von `go()` automatisch ausgelesen.

Spieltakt (fester Zeitschritt):
`update()` und `clock` laufen immer 60-mal pro Sekunde (`pgzero_shim.FPS = 60`), unabhängig von der Bildrate des Browsers – so wie ein Spiel lokal in Pygame Zero/Mu läuft.
Hintergrund: Im Browser bremst `pygame.time.Clock.tick(60)` nicht; pygbag führt die Spielschleife im Takt des Monitors aus. Ohne festen Zeitschritt liefen Spiele auf 120-Hz-Displays doppelt so schnell und Spiele mit aufwendigem Zeichnen (große, transparente Bilder) in Zeitlupe, weil Schülerspiele ihre Bewegungen pro Frame rechnen.
Der Shim sammelt deshalb die vergangene Zeit und ruft `update()` in 1/60-s-Schritten auf: Bei schnellen Monitoren werden Bilder ausgelassen, bei langsamem Zeichnen werden bis zu 5 Updates pro Bild nachgeholt. Gezeichnet (`draw()`) wird höchstens einmal pro Bild – das Spiel kann dann ruckeln, läuft aber in der richtigen Geschwindigkeit.

### Actor
Konstruktor:
`Actor(image, pos=None, **anchor_kwargs)`, z. B. `Actor("alien.png", pos=(50, 50))` oder mit Anker wie `topleft=(0, 0)`.

Positions-/Rect-Attribute:
`x`, `y`, `pos`, `center`, `centerx`, `centery`, `top`, `left`, `bottom`, `right`, `topleft`, `topright`, `bottomleft`, `bottomright`, `midtop`, `midleft`, `midright`, `midbottom`, `width`, `height`, `w`, `h`, `size`.

Kommazahl-Positionen:
Wie in pgzero (`ZRect`) werden Position und Größe als Kommazahlen gespeichert, nicht in einem ganzzahligen `pygame.Rect`. Kleine Bewegungen pro Frame (z. B. Schwerkraft `y += 0.3`) gehen dadurch nicht verloren. Folge: Positionen sind Kommazahlen (`actor.x` liefert `300.0` statt `300`) – genau wie lokal in Pygame Zero; Vergleiche wie `schlange.pos == apfel.pos` funktionieren weiterhin. Für pygame-Funktionen, die ein ganzzahliges Rect brauchen, gibt es `actor._rect` (nur lesen).

Anker (`x`, `y`, `pos`):
`x`, `y` und `pos` beziehen sich wie in pgzero auf die Bildmitte (bei Rotation mitgedreht, gleiche Formel wie pgzero), `center`, `left`, `width` usw. auf das Rechteck. Unterschiedlich wird das erst, wenn das Rechteck verändert wird, z. B. `actor.width = 200`: Dann bleibt `left` fest, und `x` liegt weiterhin eine halbe *Bild*breite rechts von `left`.

Bildwechsel:
Zuweisen an `actor.image = "neues_bild.png"` lädt das neue Bild und behält die aktuelle Position (`pos`) bei.

Methoden:
`draw()`, `colliderect(other)` (mit `Actor` oder `pygame.Rect`), `collidepoint(pos)`, `distance_to(target)`, `angle_to(target)`.

Rotation:
`actor.angle` (in Grad, gegen den Uhrzeigersinn) rotiert die Bild-Surface um die Mitte des Actors; bleibt beim Wechsel des `image` erhalten.
Bewusste Abweichung von pgzero 1.2: Dort wird nach einem Bildwechsel das neue Bild ungedreht angezeigt, obwohl `angle` gesetzt bleibt.

### screen
Zeichenmethoden:
`screen.blit(image_oder_surface, pos)`, `screen.fill(color)`, `screen.clear()`.

screen.draw:
`text(text, pos, color, fontname, fontsize)` – statt `pos` auch mit Ankern wie `center=(x, y)`, `centerx=…, centery=…`, `topright=…` usw., `line(start, end, color)`, `rect(rect, color)`, `filled_rect(rect, color)`, `circle(pos, radius, color)`, `filled_circle(pos, radius, color)`.

### Ressourcen-Laden
Bilder:
`images.load(name)` oder per Attribut `images.name` lädt aus dem `images/`-Ordner, mit oder ohne Dateiendung im Namen (`.png`, `.gif`, `.jpg`, `.jpeg` werden automatisch ergänzt); Ergebnisse werden gecacht.

Bild-Eigenschaften:
Geladene Bilder unterstützen `get_width()`, `get_height()`, `get_size()`, `get_rect()` sowie zusätzlich die Attribute `width`, `height`, `size` (wie in der pgzero-Doku, z. B. `images.tree.width`).

Schriftarten:
`fontname` in `screen.draw.text()` wird aus dem `fonts/`-Ordner geladen (`.ttf`/`.otf`), inkl. Cache.

### keyboard und keys
Tastenabfrage:
`keyboard.up`, `keyboard.a`, `keyboard.space` usw. liefern `True`/`False` je nach aktuellem Tastenstatus; `keyboard[keys.SPACE]` funktioniert ebenso.

Tastenkonstanten:
`keys.SPACE`, `keys.UP`, `keys.A` usw. – case-insensitive Lookup über alle `pygame.K_*`-Konstanten.

### mouse
Button-Konstanten:
`mouse.LEFT`, `mouse.MIDDLE`, `mouse.RIGHT`, `mouse.WHEEL_UP`, `mouse.WHEEL_DOWN`.

### clock
Zeitgesteuerte Aufrufe:
`clock.schedule(callback, delay)`, `clock.schedule_unique(callback, delay)`, `clock.schedule_interval(callback, interval)`, `clock.unschedule(callback)` – intern über Delta-Zeit pro Spieltakt statt Threads umgesetzt (browserkompatibel). Die Uhr läuft im festen Spieltakt (siehe oben), also synchron zu `update()`: Ruckelt das Spiel, laufen geplante Ereignisse (z. B. neue Gegner) im gleichen Tempo wie die Bewegungen und stauen sich nicht.
Hinweis: Ein Intervall von `0` (z. B. `clock.schedule_interval(f, random.randint(0, 2))`) ruft `f` im Shim in jedem Spieltakt auf; in echtem Pygame Zero friert das Spiel dabei sogar ein (Endlosschleife).

### Hooks (im Hauptskript definierbar)
update:
`update(dt)` – wird 60-mal pro Sekunde aufgerufen (fester Spieltakt); der Parameter `dt` ist optional angebbar und ist immer `1/60`.

draw:
`draw()` – wird nach `update()` aufgerufen, höchstens einmal pro Bild des Browsers.

Tastatur-Events:
`on_key_down(key, unicode)`, `on_key_up(key)`.

Maus-Events:
`on_mouse_down(pos, button)`, `on_mouse_up(pos, button)`, `on_mouse_move(pos, rel, buttons)`.

Alle Hook-Parameter sind optional; es werden nur die tatsächlich in der
Funktionssignatur vorhandenen Parameter übergeben (wie bei echtem pgzero).

## Noch nicht umgesetzt

Folgende PygameZero-Features stehen im Shim aktuell nicht zur Verfügung und
müssten bei Bedarf ergänzt werden:

- `sounds` und `music` (inkl. Browser-Autoplay-Einschränkungen)
- `animate()` / `Animation`
- `tone` (Tongenerator)
- `on_music_end()`
- `Rect` / `ZRect` (in pgzero als Builtin verfügbar; Ersatz: `pygame.Rect`)
- `screen.draw.textbox()` und weitere Parameter von `screen.draw.text()`
  (z. B. `width`, `align`, `shadow`, `owidth`)
- `exit()` / `quit()` beenden im Browser das Spiel nicht sauber
- `actor.collidelist()` / `actor.collidelistall()`
  (Ersatz: `pygame.Rect`-Methoden über `actor._rect`)
- `keys.K_1` usw. (pgzero-Schreibweise der Zifferntasten; im Shim `keys.K_1`
  nicht vorhanden, Ersatz: `pygame.K_1`)
- Parameter `mod` bei `on_key_down(key, mod)`
- `anchor=` im `Actor`-Konstruktor (Anker ist immer die Bildmitte)

