import math
import tkinter as tk

class HybridGlitchKnob(tk.Canvas):
    def __init__(self, parent, title, on_update):
        super().__init__(parent, width=88, height=74, bg="#141418", highlightthickness=0, cursor="hand2")
        self.title = title
        self.on_update = on_update
        self.active = False
        self.value = 0.55
        self.start_x = 0
        self.start_y = 0
        self.moved = False

        self.bind("<Button-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.redraw()

    def get_weight(self):
        return self.value if self.active else 0.0

    def set_state(self, active, val):
        self.active = active
        self.value = max(0.0, min(1.0, val))
        self.redraw()

    def _on_press(self, e):
        self.start_x, self.start_y = e.x, e.y
        self.moved = False

    def _on_drag(self, e):
        dx = (e.x - self.start_x) + (self.start_y - e.y)
        if abs(dx) > 3:
            self.moved = True
            self.active = True
            self.value = max(0.0, min(1.0, self.value + dx / 110.0))
            self.start_x, self.start_y = e.x, e.y
            self.redraw()
            self.on_update()

    def _on_release(self, e):
        if not self.moved:
            self.active = not self.active
            if self.active and self.value < 0.05:
                self.value = 0.5
            self.redraw()
            self.on_update()

    def redraw(self):
        self.delete("all")
        cx, cy, r = 44, 26, 19
        arc_col = "#ff2a2a" if self.active else "#27272e"
        fill_col = "#2a1215" if self.active else "#1c1c22"
        rim_col = "#ff4d4d" if self.active else "#3f3f46"
        txt_col = "#ffffff" if self.active else "#71717a"

        if self.active:
            self.create_oval(cx - r - 5, cy - r - 5, cx + r + 5, cy + r + 5, outline="#661111", width=2)

        self.create_arc(cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3, start=225, extent=-270, style=tk.ARC, outline="#27272e", width=3)
        if self.active and self.value > 0.01:
            self.create_arc(cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3, start=225, extent=-270 * self.value, style=tk.ARC, outline=arc_col, width=3)

        self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=fill_col, outline=rim_col, width=2)
        ang = math.radians(225 - 270 * self.value)
        px, py = cx + math.cos(ang) * (r - 3), cy - math.sin(ang) * (r - 3)
        self.create_line(cx, cy, px, py, fill="#ff4d4d" if self.active else "#52525b", width=3, capstyle=tk.ROUND)

        pct = f" {int(self.value * 100)}%" if self.active else ""
        self.create_text(cx, 55, text=self.title, font=("Arial", 7, "bold"), fill=txt_col)
        if pct:
            self.create_text(cx, 66, text=pct, font=("Arial", 7, "bold"), fill="#ff4d4d")
