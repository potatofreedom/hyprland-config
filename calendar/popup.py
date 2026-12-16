#!/usr/bin/python3
"""Календарь под часами. Открывается щелчком по времени или дате в панели,
повторный запуск закрывает.

Фон — текущие обои: theme.py при смене обоев кладёт уменьшенную копию
в ~/.cache/theme/wallpaper-small.jpg, а цвета — в ~/.config/calendar/colors.css.

  ← →  или колесо   месяц
  ↑ ↓               год
  Home / щелчок по названию месяца   сегодня
  Esc / щелчок мимо                  закрыть
"""
import calendar
import math
import sys
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = Path.home() / ".cache" / "theme"
COLORS = Path.home() / ".config" / "calendar" / "colors.css"

WIDTH, HEIGHT = 720, 404    # 16:9, чтобы обои не обрезались
RADIUS = 22
TOP = 54                    # панель 8 + 38 и ещё 8 до карточки
PANEL = 356                 # ширина стекла с сеткой
INSET = 12                  # отступ стекла от края карточки

MONTHS = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль",
          "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
MONTHS_OF = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля",
             "августа", "сентября", "октября", "ноября", "декабря"]
DAYS = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
DAYS_SHORT = ["ПН", "ВТ", "СР", "ЧТ", "ПТ", "СБ", "ВС"]


# ===== Даты =====
def weeks(year, month):
    """Шесть недель с понедельника. Всегда шесть, чтобы карточка не прыгала."""
    first = date(year, month, 1).toordinal()
    start = first - calendar.weekday(year, month, 1)
    last = date.max.toordinal()
    return [[date.fromordinal(min(max(start + 7 * w + d, 1), last)) for d in range(7)]
            for w in range(6)]


def shift(year, month, by):
    n = year * 12 + month - 1 + by
    n = min(max(n, 12), 9999 * 12 + 11)
    return n // 12, n % 12 + 1


def long_date(day):
    return f"{DAYS[day.weekday()]}, {day.day} {MONTHS_OF[day.month - 1]}"


def month_title(year, month):
    return f"{MONTHS[month - 1]} {year}"


# ===== Окно =====
def main():
    import cairo
    import gi
    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell

    def load_wallpaper():
        for name in ("wallpaper-small.jpg", "wallpaper.img"):
            try:
                pic = GdkPixbuf.Pixbuf.new_from_file(str(CACHE / name))
            except GLib.Error:
                continue
            k = max(WIDTH / pic.get_width(), HEIGHT / pic.get_height())
            w, h = math.ceil(pic.get_width() * k), math.ceil(pic.get_height() * k)
            pic = pic.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR)
            return pic.new_subpixbuf((w - WIDTH) // 2, (h - HEIGHT) // 2, WIDTH, HEIGHT)
        return None

    def frosted(pic):
        # размытие без лишних библиотек: сильно уменьшить и плавно растянуть обратно
        for w, h in ((180, 101), (45, 25), (90, 50), (180, 101), (WIDTH, HEIGHT)):
            pic = pic.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR)
        return pic

    def rounded(cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
        cr.close_path()

    class Card(Gtk.EventBox):
        """Карточка: обои, слева затемнение под часы, справа матовое стекло."""

        def __init__(self):
            super().__init__(visible_window=False, above_child=False)
            self.set_size_request(WIDTH, HEIGHT)
            self.picture = load_wallpaper()
            self.glass = frosted(self.picture) if self.picture else None
            self.connect("draw", self.paint)

        def paint(self, _widget, cr):
            ok, bg = self.get_style_context().lookup_color("bg")
            r, g, b = (bg.red, bg.green, bg.blue) if ok else (0.07, 0.07, 0.07)
            cr.save()
            rounded(cr, 0, 0, WIDTH, HEIGHT, RADIUS)
            cr.clip()
            cr.set_source_rgb(r, g, b)
            cr.paint()
            if self.picture:
                Gdk.cairo_set_source_pixbuf(cr, self.picture, 0, 0)
                cr.paint()
            shade = cairo.LinearGradient(0, HEIGHT * 0.25, 0, HEIGHT)
            shade.add_color_stop_rgba(0, r, g, b, 0.10)
            shade.add_color_stop_rgba(1, r, g, b, 0.88)
            cr.set_source(shade)
            cr.paint()

            x = WIDTH - PANEL - INSET
            rounded(cr, x, INSET, PANEL, HEIGHT - 2 * INSET, RADIUS - 8)
            cr.save()
            cr.clip_preserve()
            if self.glass:
                Gdk.cairo_set_source_pixbuf(cr, self.glass, 0, 0)
                cr.paint()
            cr.set_source_rgba(r, g, b, 0.70)
            cr.paint()
            cr.restore()
            cr.set_source_rgba(1, 1, 1, 0.11)
            cr.set_line_width(1)
            cr.stroke()

            rounded(cr, 0.5, 0.5, WIDTH - 1, HEIGHT - 1, RADIUS)
            cr.set_source_rgba(1, 1, 1, 0.16)
            cr.stroke()
            cr.restore()
            return False

    def styled(widget, *classes):
        for c in classes:
            widget.get_style_context().add_class(c)
        return widget

    class Popup(Gtk.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app)
            self.today = date.today()
            self.shown = (self.today.year, self.today.month)
            self.scrolled = 0.0

            # прозрачный слой на весь экран: щелчок мимо карточки попадает в него
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_namespace(self, "calendar")
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
            GtkLayerShell.set_exclusive_zone(self, -1)
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
            for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM,
                         GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
                GtkLayerShell.set_anchor(self, edge, True)
            visual = self.get_screen().get_rgba_visual()
            if visual:
                self.set_visual(visual)

            self.card = styled(Gtk.Box(), "card")    # держит тень
            self.card.set_halign(Gtk.Align.CENTER)
            self.card.set_valign(Gtk.Align.START)
            self.card.set_margin_top(TOP)
            face = Card()
            face.add(self.build())
            self.card.add(face)
            self.add(self.card)

            self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.SCROLL_MASK
                            | Gdk.EventMask.SMOOTH_SCROLL_MASK)
            self.connect("button-press-event", self.on_click)
            self.connect("key-press-event", self.on_key)
            self.connect("scroll-event", self.on_scroll)
            self.fill()
            self.tick()
            GLib.timeout_add_seconds(1, self.tick)

        def build(self):
            row = Gtk.Box()

            left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.END)
            left.set_margin_start(28)
            left.set_margin_bottom(24)
            self.clock = styled(Gtk.Label(xalign=0), "time")
            self.day = styled(Gtk.Label(xalign=0), "date")
            left.add(self.clock)
            left.add(self.day)
            row.pack_start(left, True, True, 0)

            right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            right.set_size_request(PANEL - 32, -1)
            right.set_margin_end(INSET + 16)
            right.set_margin_top(INSET + 12)
            right.set_margin_bottom(INSET + 10)

            head = Gtk.Box()
            self.title = styled(Gtk.Button(relief=Gtk.ReliefStyle.NONE), "month")
            self.title.connect("clicked", lambda _b: self.go_today())
            head.pack_start(self.title, False, False, 0)
            # chevron-right, chevron-left (pack_end кладёт справа налево)
            for glyph, by in ((chr(0xE06F), 1), (chr(0xE06E), -1)):
                b = styled(Gtk.Button(label=glyph, relief=Gtk.ReliefStyle.NONE), "nav")
                b.connect("clicked", lambda _b, by=by: self.move(by))
                head.pack_end(b, False, False, 0)
            right.pack_start(head, False, False, 0)

            grid = Gtk.Grid(column_homogeneous=True, row_homogeneous=True)
            for col, name in enumerate(DAYS_SHORT):
                grid.attach(styled(Gtk.Label(label=name), "weekday"), col, 0, 1, 1)
            self.cells = []
            for n in range(42):
                cell = Gtk.Label(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
                styled(cell, "day")
                grid.attach(cell, n % 7, n // 7 + 1, 1, 1)
                self.cells.append(cell)
            right.pack_start(grid, True, True, 0)
            row.pack_end(right, False, False, 0)
            return row

        def fill(self):
            year, month = self.shown
            self.title.set_label(month_title(year, month))
            days = [d for week in weeks(year, month) for d in week]
            for cell, d in zip(self.cells, days):
                cell.set_text(str(d.day))
                ctx = cell.get_style_context()
                for name, on in (("other", d.month != month), ("weekend", d.weekday() > 4),
                                 ("today", d == self.today)):
                    (ctx.add_class if on else ctx.remove_class)(name)

        def tick(self):
            now = datetime.now()
            self.clock.set_text(now.strftime("%H:%M"))
            self.day.set_text(long_date(now.date()))
            if now.date() != self.today:    # окно пережило полночь
                self.today = now.date()
                self.fill()
            return True

        def move(self, by):
            self.shown = shift(*self.shown, by)
            self.fill()

        def go_today(self):
            self.shown = (self.today.year, self.today.month)
            self.fill()

        def on_click(self, _widget, event):
            box = self.card.get_allocation()
            inside = (box.x <= event.x_root < box.x + box.width
                      and box.y <= event.y_root < box.y + box.height)
            if not inside:
                self.close()
            return True

        def on_scroll(self, _widget, event):
            # щелчок колеса приходит дважды: как шаг и как плавная прокрутка; берём вторую.
            # Тачпад шлёт мелкие доли — копим до целого шага.
            if event.direction != Gdk.ScrollDirection.SMOOTH:
                return True
            self.scrolled += event.delta_y
            step = int(self.scrolled)
            self.scrolled -= step
            if step:
                self.move(1 if step > 0 else -1)
            return True

        def on_key(self, _widget, event):
            key = Gdk.keyval_name(event.keyval)
            steps = {"Left": -1, "Right": 1, "Up": -12, "Down": 12, "Page_Up": -1, "Page_Down": 1}
            if key == "Escape":
                self.close()
            elif key == "Home":
                self.go_today()
            elif key in steps:
                self.move(steps[key])
            else:
                return False
            return True

    def activate(app):
        # второй запуск приходит сюда же, в уже работающую программу
        window = app.get_active_window()
        if window:
            window.close()
            return
        screen = Gdk.Screen.get_default()
        for path in (COLORS, HERE / "style.css"):
            css = Gtk.CssProvider()
            try:
                css.load_from_path(str(path))
            except GLib.Error as err:
                print(f"calendar: {path}: {err.message}", file=sys.stderr)
                continue
            Gtk.StyleContext.add_provider_for_screen(
                screen, css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        Popup(app).show_all()

    app = Gtk.Application(application_id="local.calendar.popup",
                          flags=Gio.ApplicationFlags.FLAGS_NONE)
    app.connect("activate", activate)
    return app.run(None)


if __name__ == "__main__":
    sys.exit(main())
