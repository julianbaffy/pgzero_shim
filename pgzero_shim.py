"""Pygbag-kompatibler Ersatz für pgzrun.

Bildet nur die tatsächlich in den Unterrichtsspielen genutzte PygameZero-API
nach (Actor, screen, keyboard, keys, clock, Hooks update/draw/on_key_down/...).
pgzrun selbst laesst sich nicht mit pygbag exportieren, da es eine synchrone
Game-Loop nutzt; dieser Shim treibt stattdessen eine asyncio-Loop, wie sie
pygbag im Browser benoetigt.
"""
import asyncio
import inspect
import math
import os

import pygame

pygame.init()
# Ein frueher (Platzhalter-)Displaymodus wird benoetigt, damit convert_alpha()
# beim Laden von Bildern auf Modulebene (vor go()) funktioniert.
pygame.display.set_mode((1, 1))

WIDTH = 600
HEIGHT = 600
TITLE = "PygameZero"
FPS = 60  # Spieltakt: so oft pro Sekunde wird update() aufgerufen

_RECT_ATTRS = {
    "top", "left", "bottom", "right", "centerx", "centery",
    "topleft", "bottomleft", "topright", "bottomright",
    "midtop", "midleft", "midright", "midbottom", "center",
    "width", "height", "w", "h", "size",
}
# pgzero verankert x/y standardmaessig an der Mitte, nicht an rect.x/rect.left.
_ALIASES = {"pos": "center", "x": "centerx", "y": "centery"}


class _ImageSurface(pygame.Surface):
    """Wie pygame.Surface, ergaenzt um pgzero-typische width/height/size-Attribute."""

    @property
    def width(self):
        return self.get_width()

    @property
    def height(self):
        return self.get_height()

    @property
    def size(self):
        return self.get_size()


class _Images:
    def __init__(self):
        self._cache = {}

    def __getattr__(self, name):
        return self.load(name)

    def load(self, name):
        if isinstance(name, pygame.Surface):
            return name
        if name in self._cache:
            return self._cache[name]
        base, ext = os.path.splitext(name)
        candidates = [name] if ext else [name + e for e in (".png", ".gif", ".jpg", ".jpeg")]
        for candidate in candidates:
            path = os.path.join("images", candidate)
            if os.path.exists(path):
                raw = pygame.image.load(path)
                surface = _ImageSurface(raw.get_size(), pygame.SRCALPHA)
                surface.blit(raw, (0, 0))
                surface = surface.convert_alpha()
                self._cache[name] = surface
                return surface
        raise FileNotFoundError(f"Bild nicht gefunden: {name}")


images = _Images()


class _Fonts:
    def __init__(self):
        self._cache = {}

    def load(self, fontname, size):
        key = (fontname, size)
        if key in self._cache:
            return self._cache[key]
        if fontname:
            path = os.path.join("fonts", fontname)
            if not os.path.exists(path):
                for ext in (".ttf", ".otf"):
                    if os.path.exists(path + ext):
                        path = path + ext
                        break
            font = pygame.font.Font(path, size)
        else:
            font = pygame.font.Font(None, size)
        self._cache[key] = font
        return font


_fonts = _Fonts()


def _float_rect_get(l, t, w, h, name):
    """Rect-Attribut aus Kommazahl-Position berechnen (wie pgzero.rect.ZRect)."""
    cx, cy = l + w / 2, t + h / 2
    return {
        "left": l, "top": t, "right": l + w, "bottom": t + h,
        "centerx": cx, "centery": cy, "center": (cx, cy),
        "topleft": (l, t), "topright": (l + w, t),
        "bottomleft": (l, t + h), "bottomright": (l + w, t + h),
        "midtop": (cx, t), "midleft": (l, cy),
        "midright": (l + w, cy), "midbottom": (cx, t + h),
        "width": w, "w": w, "height": h, "h": h, "size": (w, h),
    }[name]


def _float_rect_set(l, t, w, h, name, value):
    """Neue (l, t, w, h) nach Setzen eines Rect-Attributs (wie pgzero.rect.ZRect)."""
    if name == "left": l = value
    elif name == "top": t = value
    elif name == "right": l = value - w
    elif name == "bottom": t = value - h
    elif name == "centerx": l = value - w / 2
    elif name == "centery": t = value - h / 2
    elif name == "center": l, t = value[0] - w / 2, value[1] - h / 2
    elif name == "topleft": l, t = value
    elif name == "topright": l, t = value[0] - w, value[1]
    elif name == "bottomleft": l, t = value[0], value[1] - h
    elif name == "bottomright": l, t = value[0] - w, value[1] - h
    elif name == "midtop": l, t = value[0] - w / 2, value[1]
    elif name == "midleft": l, t = value[0], value[1] - h / 2
    elif name == "midright": l, t = value[0] - w, value[1] - h / 2
    elif name == "midbottom": l, t = value[0] - w / 2, value[1] - h
    elif name in ("width", "w"): w = value
    elif name in ("height", "h"): h = value
    elif name == "size": w, h = value
    return l, t, w, h


def _transform_anchor(ax, ay, w, h, angle):
    """Anker nach Rotation eines w x h-Bildes (identisch zu pgzero.actor)."""
    theta = -math.radians(angle)
    s, c = math.sin(theta), math.cos(theta)
    tw = abs(w * c) + abs(h * s)
    th = abs(w * s) + abs(h * c)
    cax, cay = ax - w * 0.5, ay - h * 0.5
    return tw * 0.5 + cax * c - cay * s, th * 0.5 + cax * s + cay * c


class Actor:
    # Position wird wie in pgzero als Kommazahlen gespeichert (_box = links,
    # oben, Breite, Hoehe). Ein ganzzahliges pygame.Rect wuerde kleine
    # Bewegungen (z. B. Schwerkraft 0.3 pro Frame) abschneiden.
    # x, y und pos beziehen sich wie in pgzero auf den Anker (Bildmitte, bei
    # Rotation mitgedreht), center/left/width ... auf das Rechteck.
    def __init__(self, image, pos=None, **anchor_kwargs):
        object.__setattr__(self, "image", image)
        object.__setattr__(self, "_angle", 0)
        surface = images.load(image)
        object.__setattr__(self, "_base_surf", surface)
        object.__setattr__(self, "_surf", surface)
        w, h = surface.get_size()
        object.__setattr__(self, "_box", (0, 0, w, h))
        self._calc_anchor()
        if pos is not None:
            self.pos = pos
        for name, value in anchor_kwargs.items():
            setattr(self, name, value)

    def _calc_anchor(self):
        ow, oh = self._base_surf.get_size()
        ax, ay = ow / 2, oh / 2
        if self._angle:
            ax, ay = _transform_anchor(ax, ay, ow, oh, self._angle)
        object.__setattr__(self, "_anchor", (ax, ay))

    @property
    def _rect(self):
        """Ganzzahliges pygame.Rect (z. B. fuer pygame-Funktionen wie collidelist)."""
        l, t, w, h = self._box
        return pygame.Rect(int(l), int(t), int(w), int(h))

    def __getattr__(self, name):
        if name == "angle":
            return self._angle
        if name in ("pos", "x", "y"):
            l, t, _, _ = self._box
            ax, ay = self._anchor
            return {"pos": (l + ax, t + ay), "x": l + ax, "y": t + ay}[name]
        if name in _RECT_ATTRS:
            return _float_rect_get(*self._box, name)
        raise AttributeError(name)

    def __setattr__(self, name, value):
        if name == "image":
            object.__setattr__(self, "image", value)
            object.__setattr__(self, "_base_surf", images.load(value))
            self._apply_rotation()
            return
        if name == "angle":
            object.__setattr__(self, "_angle", value % 360)
            self._apply_rotation()
            return
        if name in ("pos", "x", "y"):
            l, t, w, h = self._box
            ax, ay = self._anchor
            if name == "pos":
                l, t = value[0] - ax, value[1] - ay
            elif name == "x":
                l = value - ax
            else:
                t = value - ay
            object.__setattr__(self, "_box", (l, t, w, h))
            return
        if name in _RECT_ATTRS:
            object.__setattr__(self, "_box", _float_rect_set(*self._box, name, value))
        else:
            object.__setattr__(self, name, value)

    def _apply_rotation(self):
        # wie pgzero: Ankerposition (pos) bleibt erhalten, Groesse = gedrehtes Bild
        p = self.pos
        rotated = pygame.transform.rotate(self._base_surf, self._angle) if self._angle else self._base_surf
        object.__setattr__(self, "_surf", rotated)
        w, h = rotated.get_size()
        l, t, _, _ = self._box
        object.__setattr__(self, "_box", (l, t, w, h))
        self._calc_anchor()
        self.pos = p

    def draw(self):
        l, t, _, _ = self._box
        screen.surface.blit(self._surf, (l, t))

    @staticmethod
    def _box_of(other):
        if isinstance(other, Actor):
            return other._box
        r = pygame.Rect(other)
        return (r.x, r.y, r.w, r.h)

    def colliderect(self, other):
        l, t, w, h = self._box
        ol, ot, ow, oh = self._box_of(other)
        if w <= 0 or h <= 0 or ow <= 0 or oh <= 0:
            return False
        return l < ol + ow and ol < l + w and t < ot + oh and ot < t + h

    def collidepoint(self, *pos):
        x, y = pos[0] if len(pos) == 1 else pos
        l, t, w, h = self._box
        return l <= x < l + w and t <= y < t + h

    def distance_to(self, target):
        tx, ty = target.pos if isinstance(target, Actor) else target
        return math.hypot(tx - self.x, ty - self.y)

    def angle_to(self, target):
        tx, ty = target.pos if isinstance(target, Actor) else target
        return math.degrees(math.atan2(self.y - ty, tx - self.x))


class _Draw:
    def __init__(self, surface):
        self.surface = surface

    def text(self, text, pos=None, color=(255, 255, 255), fontname=None, fontsize=24, **kwargs):
        font = _fonts.load(fontname, fontsize)
        image = font.render(str(text), True, color)
        rect = image.get_rect()
        if pos is not None:
            rect.topleft = pos
        # Anker wie in pgzero, z. B. center=(300, 300) oder centerx=300, centery=300
        for name, value in kwargs.items():
            if name in _RECT_ATTRS and name not in ("width", "height", "w", "h", "size"):
                setattr(rect, name, value)
        self.surface.blit(image, rect)

    def line(self, start, end, color):
        pygame.draw.line(self.surface, color, start, end)

    def rect(self, rect, color):
        pygame.draw.rect(self.surface, color, rect, width=1)

    def filled_rect(self, rect, color):
        pygame.draw.rect(self.surface, color, rect)

    def circle(self, pos, radius, color):
        pygame.draw.circle(self.surface, color, pos, radius, width=1)

    def filled_circle(self, pos, radius, color):
        pygame.draw.circle(self.surface, color, pos, radius)


class Screen:
    def __init__(self, surface):
        self.surface = surface
        self.draw = _Draw(surface)

    def blit(self, image, pos):
        surface = images.load(image) if isinstance(image, str) else image
        self.surface.blit(surface, pos)

    def fill(self, color):
        self.surface.fill(color)

    def clear(self):
        self.surface.fill((0, 0, 0))


screen = Screen(pygame.Surface((1, 1)))


# pygame-Tastenkonstanten sind uneinheitlich benannt (K_UP, aber K_a), daher
# einmalig eine Lowercase-Lookup-Tabelle aufbauen statt "K_" + name.lower().
_KEY_CONSTANTS = {
    name[2:].lower(): value
    for name, value in vars(pygame).items()
    if name.startswith("K_")
}


class _Keyboard:
    def __getattr__(self, name):
        const = _KEY_CONSTANTS.get(name.lower())
        if const is None:
            raise AttributeError(name)
        return bool(pygame.key.get_pressed()[const])

    def __getitem__(self, key_const):
        return bool(pygame.key.get_pressed()[key_const])


keyboard = _Keyboard()


class _Keys:
    def __getattr__(self, name):
        const = _KEY_CONSTANTS.get(name.lower())
        if const is None:
            raise AttributeError(name)
        return const


keys = _Keys()


class _Mouse:
    LEFT = 1
    MIDDLE = 2
    RIGHT = 3
    WHEEL_UP = 4
    WHEEL_DOWN = 5


mouse = _Mouse()


class _Clock:
    def __init__(self):
        self._events = []

    def schedule(self, callback, delay):
        self._events.append({"cb": callback, "interval": None, "remaining": delay})

    def schedule_unique(self, callback, delay):
        self.unschedule(callback)
        self.schedule(callback, delay)

    def schedule_interval(self, callback, interval):
        self._events.append({"cb": callback, "interval": interval, "remaining": interval})

    def unschedule(self, callback):
        self._events = [e for e in self._events if e["cb"] != callback]

    def tick(self, dt):
        due = []
        for event in self._events:
            event["remaining"] -= dt
            if event["remaining"] <= 0:
                due.append(event)
        for event in due:
            if event["interval"] is not None:
                event["remaining"] += event["interval"]
            else:
                self._events.remove(event)
            event["cb"]()


clock = _Clock()


def _call_hook(fn, **kwargs):
    params = inspect.signature(fn).parameters
    args = {k: v for k, v in kwargs.items() if k in params}
    fn(**args)


async def _run(module_globals):
    width = module_globals.get("WIDTH", WIDTH)
    height = module_globals.get("HEIGHT", HEIGHT)
    title = module_globals.get("TITLE", TITLE)

    surface = pygame.display.set_mode((width, height))
    pygame.display.set_caption(title)
    screen.surface = surface
    screen.draw.surface = surface

    update_fn = module_globals.get("update")
    draw_fn = module_globals.get("draw")
    on_key_down_fn = module_globals.get("on_key_down")
    on_key_up_fn = module_globals.get("on_key_up")
    on_mouse_down_fn = module_globals.get("on_mouse_down")
    on_mouse_up_fn = module_globals.get("on_mouse_up")
    on_mouse_move_fn = module_globals.get("on_mouse_move")

    # Fester Zeitschritt: update() laeuft immer 60-mal pro Sekunde, egal mit
    # welcher Bildrate der Browser die Schleife antreibt. Im Browser bremst
    # pg_clock.tick(60) nicht; die Schleife laeuft dort im Takt des Monitors
    # (z. B. 120 Hz -> Spiel doppelt so schnell) oder langsamer, wenn das
    # Zeichnen teuer ist (-> Spiel in Zeitlupe). Daher wird die Spielzeit
    # gesammelt und in 1/60-s-Schritten abgearbeitet; gezeichnet wird pro Bild
    # hoechstens einmal.
    step = 1 / FPS
    toleranz = 0.002          # gleicht Messschwankungen bei echten 60 Hz aus
    max_schritte = 5          # bei sehr langsamen Geraeten nicht endlos aufholen
    akku = 0.0
    letzte_zeit = pygame.time.get_ticks() / 1000

    pg_clock = pygame.time.Clock()
    running = True
    while running:
        pg_clock.tick(FPS)    # bremst nur lokal (Desktop), im Browser wirkungslos
        jetzt = pygame.time.get_ticks() / 1000
        akku += min(jetzt - letzte_zeit, 0.25)
        letzte_zeit = jetzt

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and on_key_down_fn:
                _call_hook(on_key_down_fn, key=event.key, unicode=event.unicode)
            elif event.type == pygame.KEYUP and on_key_up_fn:
                _call_hook(on_key_up_fn, key=event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN and on_mouse_down_fn:
                _call_hook(on_mouse_down_fn, pos=event.pos, button=event.button)
            elif event.type == pygame.MOUSEBUTTONUP and on_mouse_up_fn:
                _call_hook(on_mouse_up_fn, pos=event.pos, button=event.button)
            elif event.type == pygame.MOUSEMOTION and on_mouse_move_fn:
                _call_hook(on_mouse_move_fn, pos=event.pos, rel=event.rel, buttons=event.buttons)

        if akku < step - toleranz:
            # Monitor schneller als 60 Hz: dieses Bild auslassen
            await asyncio.sleep(0)
            continue

        schritte = 0
        while akku >= step - toleranz and schritte < max_schritte:
            clock.tick(step)
            if update_fn:
                _call_hook(update_fn, dt=step)
            akku -= step
            schritte += 1
        if schritte == max_schritte:
            akku = 0.0

        if draw_fn:
            draw_fn()

        pygame.display.flip()
        await asyncio.sleep(0)  # gibt die Kontrolle an den Browser zurueck

    pygame.quit()


def go():
    caller_globals = inspect.stack()[1].frame.f_globals
    asyncio.run(_run(caller_globals))
