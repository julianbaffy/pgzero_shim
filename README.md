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

### Actor
Konstruktor:
`Actor(image, pos=None, **anchor_kwargs)`, z. B. `Actor("alien.png", pos=(50, 50))` oder mit Anker wie `topleft=(0, 0)`.

Positions-/Rect-Attribute:
`x`, `y`, `pos`, `center`, `centerx`, `centery`, `top`, `left`, `bottom`, `right`, `topleft`, `topright`, `bottomleft`, `bottomright`, `midtop`, `midleft`, `midright`, `midbottom`, `width`, `height`, `w`, `h`, `size`.

Bildwechsel:
Zuweisen an `actor.image = "neues_bild.png"` lädt das neue Bild und behält die aktuelle Position bei.

Methoden:
`draw()`, `colliderect(other)` (mit `Actor` oder `pygame.Rect`), `collidepoint(pos)`, `distance_to(target)`, `angle_to(target)`.

Rotation:
`actor.angle` (in Grad, gegen den Uhrzeigersinn) rotiert die Bild-Surface um die Mitte des Actors; bleibt beim Wechsel des `image` erhalten.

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
`clock.schedule(callback, delay)`, `clock.schedule_unique(callback, delay)`, `clock.schedule_interval(callback, interval)`, `clock.unschedule(callback)` – intern über Delta-Zeit pro Frame statt Threads umgesetzt (browserkompatibel).

### Hooks (im Hauptskript definierbar)
update:
`update(dt)` – wird pro Frame aufgerufen; der Parameter `dt` ist optional angebbar.

draw:
`draw()` – wird pro Frame nach `update()` aufgerufen.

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

