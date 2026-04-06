"""
app_tkinter.py — Simulateur M/M/1 avec Abandon
Visuel v5 : Navigation premium · Cartes ombres · KPI soignés · Score gauge
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import threading, time
from datetime import datetime

import matplotlib
matplotlib.use("TkAgg")
import matplotlib.patches as mpatches
import matplotlib.gridspec as gridspec
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
import numpy as np

try:
    from scipy import stats as sp_stats
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False

from core.simulation_des import simuler_une_realisation
from core.monte_carlo    import monte_carlo
from analyse.indicateurs import analyser_qualite, calculer_valeurs_theoriques

# ══════════════════════════════════════════════════════════════════════════════
#  PALETTE
# ══════════════════════════════════════════════════════════════════════════════
C = {
    # Fonds
    "bg"          : "#F0F2F5",
    "nav_bg"      : "#0F0F0F",
    "nav_top"     : "#171717",
    "card"        : "#FFFFFF",
    "card2"       : "#FAFAFA",
    "card_hover"  : "#FFF8E1",

    # Accents
    "red"         : "#C62828",
    "red_h"       : "#E53935",
    "red_bg"      : "#FFEBEE",
    "red_mid"     : "#EF9A9A",
    "yellow"      : "#F9A825",
    "yellow_h"    : "#FFB300",
    "yellow_bg"   : "#FFFDE7",
    "yellow_mid"  : "#FFE082",
    "green"       : "#2E7D32",
    "green_h"     : "#388E3C",
    "green_bg"    : "#E8F5E9",
    "green_mid"   : "#A5D6A7",

    # Textes
    "txt"         : "#0D0D0D",
    "txt2"        : "#424242",
    "txt3"        : "#9E9E9E",
    "txt_nav"     : "#9E9E9E",
    "txt_nav_act" : "#FFFFFF",

    # Bordures
    "border"      : "#E0E0E0",
    "border2"     : "#EEEEEE",
    "sep_nav"     : "#1F1F1F",
    "shadow"      : "#D0D0D0",

    # Boutons nav
    "btn_run"     : "#C62828",
    "btn_run_h"   : "#E53935",
    "btn_ok"      : "#2E7D32",
    "btn_ok_h"    : "#388E3C",
    "btn_dl"      : "#E65100",
    "btn_dl_h"    : "#F4511E",
    "btn_neu"     : "#37474F",
    "btn_neu_h"   : "#546E7A",

    # Statuts
    "ok"          : "#2E7D32",
    "warn"        : "#F9A825",
    "crit"        : "#C62828",

    # Graphiques
    "plot_bg"     : "#FFFFFF",
    "plot_grid"   : "#F5F5F5",
    "bar_wq"      : "#1565C0",
    "bar_lq"      : "#6A1B9A",
    "bar_rho"     : "#2E7D32",
    "bar_pa"      : "#C62828",
    "bar_w"       : "#E65100",

    "log_bg"      : "#0A0A0A",
}

# ── Polices ──────────────────────────────────────────────────────
F = {
    "brand"  : ("Segoe UI", 17, "bold"),
    "title"  : ("Segoe UI", 12, "bold"),
    "head"   : ("Segoe UI", 10, "bold"),
    "body"   : ("Segoe UI", 10),
    "small"  : ("Segoe UI", 9),
    "tiny"   : ("Segoe UI", 8),
    "nav"    : ("Segoe UI", 10, "bold"),
    "mono"   : ("Consolas", 12, "bold"),
    "mono_s" : ("Consolas", 9),
    "kpi"    : ("Consolas", 18, "bold"),
    "score"  : ("Consolas", 48, "bold"),
    "label"  : ("Segoe UI", 8),
    "sym"    : ("Segoe UI", 22, "bold"),
}


# ══════════════════════════════════════════════════════════════════════════════
#  HELPERS VISUELS
# ══════════════════════════════════════════════════════════════════════════════

def shadow_frame(parent, bg=C["card"], pad=3):
    """Crée un cadre avec effet d'ombre via un frame décalé."""
    outer = tk.Frame(parent, bg=C["shadow"])
    inner = tk.Frame(outer, bg=bg)
    inner.pack(fill=tk.BOTH, expand=True,
               padx=(0, pad), pady=(0, pad))
    return outer, inner


def sep(parent, bg=C["border"], h=1, padx=0, pady=4):
    tk.Frame(parent, bg=bg, height=h).pack(
        fill=tk.X, padx=padx, pady=pady)


# ══════════════════════════════════════════════════════════════════════════════
#  BOUTON ARRONDI
# ══════════════════════════════════════════════════════════════════════════════
class FlatButton(tk.Canvas):
    def __init__(self, parent, text, command, bg, bg_hover,
                 fg="#FFFFFF", font=None, width=220, height=38,
                 radius=8, **kw):
        if font is None:
            font = F["head"]
        try:    pbg = parent["bg"]
        except: pbg = C["bg"]
        super().__init__(parent, width=width, height=height,
                         bg=pbg, highlightthickness=0,
                         cursor="hand2", **kw)
        self._bg = bg; self._bgh = bg_hover; self._fg = fg
        self._font = font; self._txt = text; self._cmd = command
        self._r = radius
        self._width = width
        self._height = height
        self._enabled=True
        self.after_idle(lambda: self._draw(bg))
        self.bind("<Enter>",    lambda e: self._draw(bg_hover) if self._enabled else None)
        self.bind("<Leave>",    lambda e: self._draw(bg)       if self._enabled else None)
        self.bind("<Button-1>", lambda e: command()            if self._enabled else None)

    def _draw(self, color):
        try:
            if not self.winfo_exists(): return
            self.delete("all")
        except tk.TclError:
            return
        r, w, h = self._r, self._width, self._height
        fg   = self._fg if self._enabled else "#AAAAAA"
        fill = color    if self._enabled else "#CCCCCC"
        for x0,y0,x1,y1,s in [(0,0,2*r,2*r,90),(w-2*r,0,w,2*r,0),
                                (0,h-2*r,2*r,h,180),(w-2*r,h-2*r,w,h,270)]:
            self.create_arc(x0,y0,x1,y1,start=s,extent=90,fill=fill,outline=fill)
        self.create_rectangle(r,0,w-r,h,fill=fill,outline=fill)
        self.create_rectangle(0,r,w,h-r,fill=fill,outline=fill)
        self.create_text(w//2,h//2,text=self._txt,fill=fg,
                         font=self._font,anchor="center")

    def configure(self, **kw):
        if "state" in kw:
            self._enabled = kw.pop("state") != "disabled"
            col = self._bg if self._enabled else "#CCCCCC"
            self.after_idle(lambda c=col: self._draw(c))
        if kw: super().configure(**kw)

    def update_text(self, txt):
        self._txt = txt
        self.after_idle(lambda: self._draw(self._bg))


# ══════════════════════════════════════════════════════════════════════════════
#  BOUTON NAVIGATION
# ══════════════════════════════════════════════════════════════════════════════
class NavButton(tk.Frame):
    def __init__(self, parent, icon, label, command, **kw):
        super().__init__(parent, bg=C["nav_bg"], cursor="hand2", **kw)
        self._active = False
        self._cmd    = command

        # Indicateur actif (trait vertical gauche)
        self._indicator = tk.Frame(self, bg=C["nav_bg"], width=3)
        self._indicator.pack(side=tk.LEFT, fill=tk.Y)

        inner = tk.Frame(self, bg=C["nav_bg"])
        inner.pack(side=tk.LEFT, fill=tk.BOTH, expand=True,
                   padx=(10, 14), pady=11)

        self._ico = tk.Label(inner, text=icon, font=("Segoe UI", 14),
                             bg=C["nav_bg"], fg="#444444")
        self._ico.pack(side=tk.LEFT)
        self._lbl = tk.Label(inner, text=label, font=F["nav"],
                             bg=C["nav_bg"], fg=C["txt_nav"])
        self._lbl.pack(side=tk.LEFT, padx=(10, 0))

        for w in (self, inner, self._ico, self._lbl):
            w.bind("<Button-1>", lambda e: self._cmd())
            w.bind("<Enter>",    lambda e: self._on_hover(True))
            w.bind("<Leave>",    lambda e: self._on_hover(False))

    def _on_hover(self, on):
        if self._active:
            return
        bg = "#1C1C1C" if on else C["nav_bg"]
        for w in (self, self._ico, self._lbl):
            w.configure(bg=bg)

    def set_active(self, state):
        self._active = state
        if state:
            bg   = "#1A1A1A"
            ind  = C["yellow"]
            fgi  = C["yellow"]
            fgt  = "#FFFFFF"
        else:
            bg   = C["nav_bg"]
            ind  = C["nav_bg"]
            fgi  = "#444444"
            fgt  = C["txt_nav"]
        self._indicator.configure(bg=ind)
        for w in (self, self._ico, self._lbl):
            w.configure(bg=bg)
        self._ico.configure(fg=fgi)
        self._lbl.configure(fg=fgt)


# ══════════════════════════════════════════════════════════════════════════════
#  CARTE KPI  (avec ombre et bandeau coloré)
# ══════════════════════════════════════════════════════════════════════════════
class CarteKPI(tk.Frame):
    def __init__(self, parent, label, symbole="", icon="",
                 accent=C["yellow"], **kw):
        # Conteneur externe (ombre)
        super().__init__(parent, bg=C["shadow"], **kw)
        self._accent = accent

        # Carte interne
        card = tk.Frame(self, bg=C["card"])
        card.pack(fill=tk.BOTH, expand=True, padx=(0,2), pady=(0,2))

        # Bandeau couleur en haut
        tk.Frame(card, bg=accent, height=4).pack(fill=tk.X)

        body = tk.Frame(card, bg=C["card"])
        body.pack(fill=tk.BOTH, expand=True, padx=14, pady=10)

        # Ligne icône + label
        hdr = tk.Frame(body, bg=C["card"])
        hdr.pack(fill=tk.X)
        tk.Label(hdr, text=icon, font=("Segoe UI",13),
                 bg=C["card"], fg=accent).pack(side=tk.LEFT)
        tk.Label(hdr, text=f"  {label}", font=F["small"],
                 bg=C["card"], fg=C["txt3"]).pack(side=tk.LEFT)

        # Valeur simulée (grande)
        self.var_sim = tk.StringVar(value="—")
        self.lbl_sim = tk.Label(body, textvariable=self.var_sim,
                                font=F["kpi"], bg=C["card"], fg=C["txt"])
        self.lbl_sim.pack(anchor="w", pady=(6, 0))

        # Valeur théorique (secondaire)
        row = tk.Frame(body, bg=C["card"])
        row.pack(fill=tk.X, pady=(2, 0))
        tk.Label(row, text="Théorique :", font=F["tiny"],
                 bg=C["card"], fg=C["txt3"]).pack(side=tk.LEFT)
        self.var_th = tk.StringVar(value="—")
        tk.Label(row, textvariable=self.var_th,
                 font=(F["tiny"][0], F["tiny"][1], "bold"),
                 bg=C["card"], fg=C["green"]).pack(side=tk.LEFT, padx=(4,0))

    def set_sim(self, v):
        self.var_sim.set(v)

    def set_th(self, v):
        self.var_th.set(v)

    def reset(self):
        self.var_sim.set("—")
        self.var_th.set("—")
        self.lbl_sim.configure(fg=C["txt"])

    def flash(self, col):
        self.lbl_sim.configure(fg=col)
        self.after(2000, lambda: self.lbl_sim.configure(fg=C["txt"]))


# ══════════════════════════════════════════════════════════════════════════════
#  BARRE DE PROGRESSION (Canvas animée)
# ══════════════════════════════════════════════════════════════════════════════
class ProgressBar(tk.Canvas):
    def __init__(self, parent, width=183, height=6, **kw):
        try:    pbg = parent["bg"]
        except: pbg = C["nav_bg"]
        super().__init__(parent, width=width, height=height,
                         bg=pbg, highlightthickness=0, **kw)
        self._width = width
        self._height = height
        self._pct = 0.0
        self._draw()

    def _draw(self):
        try:
            if not self.winfo_exists(): return
            self.delete("all")
        except tk.TclError:
            return
        # Fond
        self.create_rectangle(0, 0, self._width, self._height,
                              fill="#2A2A2A", outline="")
        # Barre
        if self._pct > 0:
            w_fill = int(self._width * self._pct / 100)
            col = (C["green"] if self._pct >= 100
                   else C["yellow"] if self._pct >= 50
                   else C["red"])
            self.create_rectangle(0, 0, w_fill, self._height,
                                  fill=col, outline="")

    def set(self, pct):
        self._pct = max(0.0, min(100.0, pct))
        self._draw()

    def reset(self):
        self._pct = 0.0
        self._draw()


# ══════════════════════════════════════════════════════════════════════════════
#  APPLICATION PRINCIPALE
# ══════════════════════════════════════════════════════════════════════════════
class SimulateurApp(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("Simulateur M/M/1  ·  Monte Carlo + DES")
        self.geometry("1340x840")
        self.minsize(1100, 720)
        self.configure(bg=C["bg"])

        self._res    = None
        self._analyse= None
        self._th     = None
        self._params = None
        self._figs   = {}
        self._raw    = {}
        self._sim_n  = 0

        self._init_vars()
        self._build()
        self._show_page("params")

    # ─────────────────────────────────────────────────────────────
    def _init_vars(self):
        self.var_lambda = tk.DoubleVar(value=0.8)
        self.var_mu     = tk.DoubleVar(value=1.0)
        self.var_theta  = tk.DoubleVar(value=0.2)
        self.var_K      = tk.IntVar(value=10)
        self.var_nsim   = tk.IntVar(value=1000)
        self.var_tmax   = tk.DoubleVar(value=200.0)
        self.var_score  = tk.StringVar(value="—")
        self.var_statut = tk.StringVar(value="En attente")
        self.var_little = tk.StringVar(value="—")
        self.var_prog   = tk.StringVar(value="")

    # ══════════════════════════════════════════════════════════════
    #  STRUCTURE PRINCIPALE
    # ══════════════════════════════════════════════════════════════
    def _build(self):
        self._build_titlebar()
        body = tk.Frame(self, bg=C["bg"])
        body.pack(fill=tk.BOTH, expand=True)
        self._build_nav(body)
        self._content = tk.Frame(body, bg=C["bg"])
        self._content.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._pages = {
            "params"    : self._build_page_params(self._content),
            "resultats" : self._build_page_resultats(self._content),
            "score"     : self._build_page_score(self._content),
            "graphiques": self._build_page_graphiques(self._content),
            "journal"   : self._build_page_journal(self._content),
        }

    # ── BARRE DE TITRE ───────────────────────────────────────────
    def _build_titlebar(self):
        bar = tk.Frame(self, bg=C["nav_top"])
        bar.pack(fill=tk.X)

        # Logo zone
        left = tk.Frame(bar, bg=C["nav_top"])
        left.pack(side=tk.LEFT, padx=20, pady=10)

        # Pastilles colorées
        dots = tk.Frame(left, bg=C["nav_top"])
        dots.pack(side=tk.LEFT, padx=(0,12))
        for col in (C["red"], C["yellow"], C["green"]):
            c = tk.Canvas(dots, width=10, height=10,
                          bg=C["nav_top"], highlightthickness=0)
            c.create_oval(1,1,9,9, fill=col, outline="")
            c.pack(side=tk.LEFT, padx=2)

        tk.Label(left, text="M/M/1", font=F["brand"],
                 bg=C["nav_top"], fg="#FFFFFF").pack(side=tk.LEFT)
        tk.Label(left, text="  Simulator",
                 font=("Segoe UI", 12), bg=C["nav_top"],
                 fg="#555555").pack(side=tk.LEFT)

        # Sous-titre droit
        right = tk.Frame(bar, bg=C["nav_top"])
        right.pack(side=tk.RIGHT, padx=20)
        tk.Label(right,
                 text="File d'attente M/M/1 avec impatience  ·  Monte Carlo + DES",
                 font=F["small"], bg=C["nav_top"], fg="#444444").pack()

        # Bande tricolore épaisse (4px chacun)
        stripe = tk.Frame(self, height=4)
        stripe.pack(fill=tk.X)
        for col in (C["red"], C["yellow"], C["green"]):
            tk.Frame(stripe, bg=col, height=4).pack(
                side=tk.LEFT, fill=tk.X, expand=True)

    # ── NAVIGATION NOIRE PREMIUM ─────────────────────────────────
    def _build_nav(self, parent):
        nav = tk.Frame(parent, bg=C["nav_bg"], width=220)
        nav.pack(side=tk.LEFT, fill=tk.Y)
        nav.pack_propagate(False)

        # Section APP
        app_lbl = tk.Frame(nav, bg=C["nav_bg"])
        app_lbl.pack(fill=tk.X, padx=14, pady=(14, 4))
        tk.Label(app_lbl, text="NAVIGATION", font=F["label"],
                 bg=C["nav_bg"], fg="#333333").pack(anchor="w")

        sep(nav, C["sep_nav"], pady=4)

        # Boutons de navigation
        defs = [
            ("⚙",  "Paramètres",  "params"),
            ("📊", "Résultats",   "resultats"),
            ("🏆", "Score QoS",   "score"),
            ("📈", "Graphiques",  "graphiques"),
            ("📋", "Journal",     "journal"),
        ]
        self._nav_btns = {}
        for icon, label, key in defs:
            btn = NavButton(nav, icon, label,
                            command=lambda k=key: self._show_page(k))
            btn.pack(fill=tk.X)
            self._nav_btns[key] = btn

        sep(nav, C["sep_nav"], pady=8)

        # ρ live — widget compact
        frm_rho = tk.Frame(nav, bg=C["nav_bg"])
        frm_rho.pack(fill=tk.X, padx=16, pady=(0,8))
        tk.Label(frm_rho, text="CHARGE  ρ = λ/μ",
                 font=F["label"], bg=C["nav_bg"], fg="#333333").pack(anchor="w")
        self.lbl_rho = tk.Label(frm_rho, text="0.800",
                                 font=("Consolas", 26, "bold"),
                                 bg=C["nav_bg"], fg=C["yellow"])
        self.lbl_rho.pack(anchor="w")
        self.lbl_rho_status = tk.Label(frm_rho, text="Système stable",
                                        font=F["tiny"],
                                        bg=C["nav_bg"], fg="#555555")
        self.lbl_rho_status.pack(anchor="w", pady=(0,4))
        self.var_lambda.trace_add("write", self._rho_live)
        self.var_mu.trace_add("write",     self._rho_live)

        # Barre de progression simulation
        prog_frm = tk.Frame(nav, bg=C["nav_bg"])
        prog_frm.pack(fill=tk.X, padx=16, pady=(0,8))
        self.lbl_prog_txt = tk.Label(prog_frm, textvariable=self.var_prog,
                                      font=F["tiny"], bg=C["nav_bg"],
                                      fg="#555555", anchor="w")
        self.lbl_prog_txt.pack(fill=tk.X)
        self.prog_bar = ProgressBar(prog_frm, width=188, height=5)
        self.prog_bar.pack(pady=(2,0))

        sep(nav, C["sep_nav"], pady=(0,8))

        # Boutons d'action
        btn_frame = tk.Frame(nav, bg=C["nav_bg"])
        btn_frame.pack(fill=tk.X, padx=16)

        self.btn_simuler = FlatButton(
            btn_frame, "▶   SIMULER", self._lancer,
            C["btn_run"], C["btn_run_h"],
            font=("Segoe UI", 11, "bold"),
            width=188, height=44)
        self.btn_simuler.pack(pady=(0,6))

        self.btn_score_nav = FlatButton(
            btn_frame, "🏆  Score",
            lambda: self._show_page("score"),
            C["btn_neu"], C["btn_neu_h"],
            width=188, height=34)
        self.btn_score_nav.pack(pady=(0,4))
        self.btn_score_nav.configure(state="disabled")

        self.btn_graph_nav = FlatButton(
            btn_frame, "📈  Graphiques",
            lambda: self._show_page("graphiques"),
            C["btn_ok"], C["btn_ok_h"],
            width=188, height=34)
        self.btn_graph_nav.pack(pady=(0,4))
        self.btn_graph_nav.configure(state="disabled")

        self.btn_reinit = FlatButton(
            btn_frame, "↺  Réinitialiser", self._reinit,
            "#252525", "#303030",
            fg="#888888", width=188, height=30)
        self.btn_reinit.pack(pady=(0,4))

        # Version en bas
        tk.Label(nav, text="v5.0  ·  Simulateur M/M/1",
                 font=F["tiny"], bg=C["nav_bg"],
                 fg="#222222").pack(side=tk.BOTTOM, pady=10)

    def _show_page(self, key):
        for f in self._pages.values():
            f.pack_forget()
        self._pages[key].pack(fill=tk.BOTH, expand=True)
        for k, b in self._nav_btns.items():
            b.set_active(k == key)

    # ══════════════════════════════════════════════════════════════
    #  HELPERS LAYOUT
    # ══════════════════════════════════════════════════════════════
    def _page_header(self, parent, title, subtitle="", accent=C["red"]):
        """En-tête de page avec bordure colorée gauche."""
        bar = tk.Frame(parent, bg=C["card"])
        bar.pack(fill=tk.X)
        # Trait vertical coloré
        tk.Frame(bar, bg=accent, width=5).pack(side=tk.LEFT, fill=tk.Y)
        inner = tk.Frame(bar, bg=C["card"])
        inner.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=16, pady=12)
        tk.Label(inner, text=title, font=F["title"],
                 bg=C["card"], fg=C["txt"]).pack(anchor="w")
        if subtitle:
            tk.Label(inner, text=subtitle, font=F["small"],
                     bg=C["card"], fg=C["txt3"]).pack(anchor="w")
        # Ombre sous le header
        tk.Frame(parent, bg=C["border"], height=1).pack(fill=tk.X)
        tk.Frame(parent, bg=C["bg"], height=2).pack(fill=tk.X)

    def _section_header(self, parent, title, accent=C["yellow"], bg=C["card"]):
        """En-tête de section avec fond légèrement teinté."""
        frm = tk.Frame(parent, bg=bg)
        frm.pack(fill=tk.X)
        tk.Frame(frm, bg=accent, width=4).pack(side=tk.LEFT, fill=tk.Y)
        tk.Label(frm, text=f"  {title}", font=F["head"],
                 bg=bg, fg=C["txt"]).pack(side=tk.LEFT, pady=8)
        tk.Frame(parent, bg=C["border2"], height=1).pack(fill=tk.X)

    def _card(self, parent, pady=(0,10), padx=0, expand=False):
        """Carte blanche avec ombre légère."""
        outer = tk.Frame(parent, bg=C["shadow"])
        outer.pack(fill=tk.X if not expand else tk.BOTH,
                   expand=expand, padx=padx, pady=pady)
        inner = tk.Frame(outer, bg=C["card"])
        inner.pack(fill=tk.BOTH, expand=True, padx=(0,2), pady=(0,2))
        return inner

    def _scrollable(self, parent):
        """Crée un conteneur scrollable."""
        container = tk.Frame(parent, bg=C["bg"])
        container.pack(fill=tk.BOTH, expand=True)
        canvas = tk.Canvas(container, bg=C["bg"],
                           highlightthickness=0, borderwidth=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical",
                                  command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        frame = tk.Frame(canvas, bg=C["bg"])
        window = canvas.create_window((0,0), window=frame, anchor="nw")

        def _on_frame_configure(e):
            canvas.configure(scrollregion=canvas.bbox("all"))
        def _on_canvas_configure(e):
            canvas.itemconfig(window, width=e.width)
        frame.bind("<Configure>", _on_frame_configure)
        canvas.bind("<Configure>", _on_canvas_configure)

        def _on_mousewheel(e):
            canvas.yview_scroll(int(-1*(e.delta/120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel)

        return frame

    # ══════════════════════════════════════════════════════════════
    #  PAGE — PARAMÈTRES
    # ══════════════════════════════════════════════════════════════
    def _build_page_params(self, parent):
        page = tk.Frame(parent, bg=C["bg"])
        self._page_header(page, "⚙   Paramètres de Simulation",
                          "Configurez le modèle M/M/1 avec impatience client",
                          C["yellow"])
        scroll = self._scrollable(page)

        # ── Section Modèle ───────────────────────────────────────
        s1 = self._card(scroll, pady=(0,10))
        self._section_header(s1, "🔧  Paramètres du Modèle", C["yellow"])
        g1 = tk.Frame(s1, bg=C["card"])
        g1.pack(fill=tk.X, padx=16, pady=(8,16))

        mparams = [
            ("λ", "Taux d'arrivée",  self.var_lambda, 0.01,10.0,0.05,
             "Arrivées par unité de temps", C["bar_wq"]),
            ("μ", "Taux de service", self.var_mu,     0.01,10.0,0.05,
             "Clients servis par unité de temps", C["bar_rho"]),
            ("θ", "Impatience",      self.var_theta,  0.0, 10.0,0.05,
             "Taux d'abandon (0 = patience infinie)", C["bar_pa"]),
            ("K", "Capacité file",   self.var_K,      1,   200, 1,
             "Nombre max de clients en attente", C["bar_lq"]),
        ]
        for i,(sym,lbl,var,lo,hi,step,tip,col) in enumerate(mparams):
            self._input_card(g1, sym, lbl, var, lo, hi, step, tip, col,
                             row=i//2, col=i%2)
        g1.columnconfigure(0, weight=1)
        g1.columnconfigure(1, weight=1)

        # ── Section Monte Carlo ──────────────────────────────────
        s2 = self._card(scroll, pady=(0,10))
        self._section_header(s2, "🎲  Paramètres Monte Carlo", C["green"])
        g2 = tk.Frame(s2, bg=C["card"])
        g2.pack(fill=tk.X, padx=16, pady=(8,16))
        sparams = [
            ("N", "N_sim — Réalisations", self.var_nsim, 100, 5000,100,
             "Simulations indépendantes", C["bar_rho"]),
            ("T", "T_max — Durée (ut)",   self.var_tmax, 10.0,2000,10,
             "Horizon temporel par réalisation", C["bar_w"]),
        ]
        for i,(sym,lbl,var,lo,hi,step,tip,col) in enumerate(sparams):
            self._input_card(g2, sym, lbl, var, lo, hi, step, tip, col,
                             row=0, col=i)
        g2.columnconfigure(0, weight=1)
        g2.columnconfigure(1, weight=1)

        # ── Stabilité ────────────────────────────────────────────
        s3 = self._card(scroll, pady=(0,10))
        self._section_header(s3, "📐  Stabilité du Système", C["green"])
        f3 = tk.Frame(s3, bg=C["card"])
        f3.pack(fill=tk.X, padx=16, pady=(10,16))
        self.lbl_recap_rho = tk.Label(
            f3, text="ρ = 0.800  ·  ✓  Système STABLE",
            font=("Consolas",13,"bold"), bg=C["card"], fg=C["green"])
        self.lbl_recap_rho.pack(anchor="w", pady=(0,6))
        tk.Label(f3,
                 text="Si ρ ≥ 1 et θ = 0, le système diverge — "
                      "les formules M/M/1 théoriques ne sont plus valides.",
                 font=F["small"], bg=C["card"], fg=C["txt3"],
                 wraplength=760).pack(anchor="w")
        self.var_lambda.trace_add("write", self._update_recap)
        self.var_mu.trace_add("write",     self._update_recap)

        # ── Boutons ──────────────────────────────────────────────
        btn_row = tk.Frame(scroll, bg=C["bg"])
        btn_row.pack(pady=(8,20))
        self.btn_lancer_p = FlatButton(
            btn_row, "▶   LANCER LA SIMULATION", self._lancer,
            C["btn_run"], C["btn_run_h"],
            font=("Segoe UI", 12, "bold"), width=290, height=50)
        self.btn_lancer_p.pack(side=tk.LEFT, padx=8)
        self.btn_reinit_p = FlatButton(
            btn_row, "↺  Réinitialiser", self._reinit,
            "#424242", "#505050", fg="#CCCCCC", width=160, height=50)
        self.btn_reinit_p.pack(side=tk.LEFT, padx=8)

        return page

    def _input_card(self, parent, sym, label, var, lo, hi, step,
                    tip, accent, row, col):
        """Carte de saisie d'un paramètre."""
        # Fond légèrement gris avec ombre
        outer = tk.Frame(parent, bg=C["shadow"])
        outer.grid(row=row, column=col, padx=6, pady=6, sticky="nsew")
        inner = tk.Frame(outer, bg=C["card"])
        inner.pack(fill=tk.BOTH, expand=True, padx=(0,2), pady=(0,2))

        # En-tête colorée
        top_band = tk.Frame(inner, bg=accent, height=3)
        top_band.pack(fill=tk.X)

        content = tk.Frame(inner, bg=C["card"])
        content.pack(fill=tk.BOTH, expand=True, padx=14, pady=10)

        # Symbole + label
        hdr = tk.Frame(content, bg=C["card"])
        hdr.pack(fill=tk.X)
        tk.Label(hdr, text=sym, font=("Consolas", 20, "bold"),
                 bg=C["card"], fg=accent).pack(side=tk.LEFT)
        title_frm = tk.Frame(hdr, bg=C["card"])
        title_frm.pack(side=tk.LEFT, padx=(10,0))
        tk.Label(title_frm, text=label, font=F["head"],
                 bg=C["card"], fg=C["txt"]).pack(anchor="w")
        tk.Label(title_frm, text=tip, font=F["tiny"],
                 bg=C["card"], fg=C["txt3"]).pack(anchor="w")

        # Spinbox stylisée
        tk.Spinbox(
            content, textvariable=var, from_=lo, to=hi, increment=step,
            font=("Consolas", 15, "bold"), width=10,
            bg=C["card2"], fg=C["txt"],
            insertbackground=C["txt"],
            buttonbackground=C["border"],
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=C["border"],
            highlightcolor=accent
        ).pack(fill=tk.X, pady=(8,0))

    # ══════════════════════════════════════════════════════════════
    #  PAGE — RÉSULTATS
    # ══════════════════════════════════════════════════════════════
    def _build_page_resultats(self, parent):
        page = tk.Frame(parent, bg=C["bg"])
        self._page_header(page, "📊  Résultats de Simulation",
                          "Estimateurs Monte Carlo avec intervalles de confiance à 95%",
                          C["green"])
        scroll = self._scrollable(page)

        # ── KPI en grille 2×3 ────────────────────────────────────
        s1 = self._card(scroll, pady=(0,10))
        self._section_header(s1, "📐  Indicateurs de Performance", C["green"])
        grid = tk.Frame(s1, bg=C["card"])
        grid.pack(fill=tk.X, padx=14, pady=(8,14))

        kpi_defs = [
            ("Wq", "Attente en file (ut)",         "⏱", C["bar_wq"]),
            ("Lq", "Longueur de la file",           "👥", C["bar_lq"]),
            ("ρ",  "Occupation du serveur",         "⚡", C["bar_rho"]),
            ("Pa", "Taux d'abandon",                "🚪", C["bar_pa"]),
            ("W",  "Temps total dans le système",   "🕐", C["bar_w"]),
        ]
        self.cartes = []
        for i,(sym,lbl,ico,acc) in enumerate(kpi_defs):
            c = CarteKPI(grid, lbl, sym, ico, accent=acc)
            c.grid(row=i//2, column=i%2, padx=6, pady=6, sticky="nsew")
            self.cartes.append(c)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        # ── Bandeau QoS ──────────────────────────────────────────
        s2 = self._card(scroll, pady=(0,10))
        self._section_header(s2, "🎯  Qualité de Service Globale", C["yellow"])
        qos = tk.Frame(s2, bg=C["card"])
        qos.pack(fill=tk.X, padx=14, pady=(10,14))

        # Score, Statut, Loi de Little — en 3 boîtes
        for label, var_or_lbl, fg_col, is_var in [
            ("Score QoS",    self.var_score,  C["yellow"], True),
            ("Loi de Little",self.var_little, C["txt"],    True),
        ]:
            box_out = tk.Frame(qos, bg=C["shadow"])
            box_out.pack(side=tk.LEFT, padx=(0,10), pady=4)
            box = tk.Frame(box_out, bg=C["card"])
            box.pack(padx=(0,2), pady=(0,2), ipadx=16, ipady=6)
            tk.Label(box, text=label, font=F["tiny"],
                     bg=C["card"], fg=C["txt3"]).pack(pady=(8,0))
            if is_var:
                tk.Label(box, textvariable=var_or_lbl,
                         font=("Consolas",15,"bold"),
                         bg=C["card"], fg=fg_col).pack(pady=(2,8))

        # Statut séparé (label mutable)
        box_out2 = tk.Frame(qos, bg=C["shadow"])
        box_out2.pack(side=tk.LEFT, padx=(0,10), pady=4)
        box2 = tk.Frame(box_out2, bg=C["card"])
        box2.pack(padx=(0,2), pady=(0,2), ipadx=16, ipady=6)
        tk.Label(box2, text="Statut", font=F["tiny"],
                 bg=C["card"], fg=C["txt3"]).pack(pady=(8,0))
        self.lbl_statut = tk.Label(box2, textvariable=self.var_statut,
                                    font=("Segoe UI",12,"bold"),
                                    bg=C["card"], fg=C["txt2"])
        self.lbl_statut.pack(pady=(2,8))

        # ── Alertes ──────────────────────────────────────────────
        s3 = self._card(scroll, pady=(0,10))
        self._section_header(s3, "⚠  Alertes & Recommandations", C["red"])
        self.frm_alertes = tk.Frame(s3, bg=C["card"])
        self.frm_alertes.pack(fill=tk.X, padx=14, pady=(6,14))
        self.lbl_no_alert = tk.Label(
            self.frm_alertes,
            text="  Aucune simulation lancée — les alertes apparaîtront ici.",
            font=F["small"], bg=C["card"], fg=C["txt3"])
        self.lbl_no_alert.pack(anchor="w", pady=6)

        return page

    # ══════════════════════════════════════════════════════════════
    #  PAGE — SCORE
    # ══════════════════════════════════════════════════════════════
    def _build_page_score(self, parent):
        page = tk.Frame(parent, bg=C["bg"])
        self._page_header(page, "🏆  Score de Qualité de Service",
                          "Analyse détaillée — indicateurs vs seuils, score par dimension",
                          C["yellow"])

        body = tk.Frame(page, bg=C["bg"])
        body.pack(fill=tk.BOTH, expand=True)

        # Placeholder
        self._score_ph = tk.Frame(body, bg=C["card"])
        self._score_ph.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        tk.Label(self._score_ph,
                 text="🏆\n\nLancez une simulation pour afficher\nle score de qualité de service.",
                 font=("Segoe UI", 14), bg=C["card"],
                 fg=C["txt3"], justify=tk.CENTER).pack(expand=True)

        # Conteneur dynamique
        self._score_content = tk.Frame(body, bg=C["bg"])

        return page

    def _build_score_content(self):
        for w in self._score_content.winfo_children():
            w.destroy()
        self._score_ph.pack_forget()
        self._score_content.pack(fill=tk.BOTH, expand=True)

        res = self._res
        an  = self._analyse
        p   = self._params

        score_val = an.score
        col_score = (C["green"] if score_val >= 80
                     else C["yellow"] if score_val >= 50 else C["red"])
        bg_score  = (C["green_bg"] if score_val >= 80
                     else C["yellow_bg"] if score_val >= 50 else C["red_bg"])

        # ── Ligne supérieure : score + params ────────────────────
        top = tk.Frame(self._score_content, bg=C["bg"])
        top.pack(fill=tk.X, padx=20, pady=(12,6))

        # Boîte score
        sc_out = tk.Frame(top, bg=C["shadow"])
        sc_out.pack(side=tk.LEFT, padx=(0,12))
        sc_in  = tk.Frame(sc_out, bg=bg_score)
        sc_in.pack(padx=(0,3), pady=(0,3), ipadx=22, ipady=10)
        tk.Label(sc_in, text="SCORE GLOBAL",
                 font=("Segoe UI",9,"bold"),
                 bg=bg_score, fg=col_score).pack(pady=(12,0))
        tk.Label(sc_in, text=f"{score_val:.0f}",
                 font=("Consolas",54,"bold"),
                 bg=bg_score, fg=col_score).pack()
        tk.Label(sc_in, text="/ 100",
                 font=("Segoe UI",10), bg=bg_score, fg=C["txt3"]).pack()
        emoji = "🟢" if score_val>=80 else "🟡" if score_val>=50 else "🔴"
        tk.Label(sc_in, text=f"{emoji}  {an.statut}",
                 font=("Segoe UI",12,"bold"),
                 bg=bg_score, fg=col_score).pack(pady=(4,14))

        # Boîte paramètres de la simulation
        p_out = tk.Frame(top, bg=C["shadow"])
        p_out.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        p_in  = tk.Frame(p_out, bg=C["card"])
        p_in.pack(fill=tk.BOTH, expand=True, padx=(0,3), pady=(0,3),
                  ipadx=14, ipady=8)
        tk.Label(p_in, text="PARAMÈTRES DE SIMULATION",
                 font=("Segoe UI",8,"bold"),
                 bg=C["card"], fg=C["txt3"]).pack(anchor="w", pady=(10,4), padx=12)
        params_txt = [
            (f"λ = {p['lambda_']}", "Taux d'arrivée",   C["bar_wq"]),
            (f"μ = {p['mu']}",      "Taux de service",  C["bar_rho"]),
            (f"θ = {p['theta']}",   "Impatience",       C["bar_pa"]),
            (f"K = {p['K']}",       "Capacité file",    C["bar_lq"]),
            (f"N = {p['N_sim']}",   "Réalisations",     C["bar_w"]),
            (f"T = {p['T_max']}",   "T_max",            C["txt3"]),
        ]
        pgrid = tk.Frame(p_in, bg=C["card"])
        pgrid.pack(fill=tk.X, padx=12, pady=(0,10))
        for i,(val,lbl,col) in enumerate(params_txt):
            pf = tk.Frame(pgrid, bg=C["card2"],
                          highlightthickness=1,
                          highlightbackground=C["border"])
            pf.grid(row=i//3, column=i%3, padx=4, pady=3, sticky="nsew")
            tk.Label(pf, text=val, font=("Consolas",11,"bold"),
                     bg=C["card2"], fg=col).pack(padx=10, pady=(6,0))
            tk.Label(pf, text=lbl, font=F["tiny"],
                     bg=C["card2"], fg=C["txt3"]).pack(padx=10, pady=(0,6))
        for c in range(3):
            pgrid.columnconfigure(c, weight=1)

        # ── Graphiques matplotlib ─────────────────────────────────
        fig_s = Figure(figsize=(12, 4.2), facecolor=C["bg"])
        gs    = gridspec.GridSpec(1, 3, figure=fig_s,
                                  wspace=0.36,
                                  left=0.05, right=0.97,
                                  top=0.84, bottom=0.16)

        # --- 1 : Jauge circulaire (Canvas tkinter) + Graphe barres
        # --- 1 : Barres indicateurs vs seuils
        ax1 = fig_s.add_subplot(gs[0])
        ax1.set_facecolor(C["plot_bg"])
        inds   = ["Wq", "Lq", "ρ", "Pa (%)"]
        vsim   = [res.wq_moy, res.lq_moy, res.rho_moy, res.pa_moy*100]
        seuils = [3.0, None, 0.85, 10.0]
        cols_b = []
        for v, s in zip(vsim, seuils):
            if s is None:   cols_b.append(C["bar_lq"])
            elif v > s:     cols_b.append(C["red"])
            elif v > s*0.9: cols_b.append(C["yellow"])
            else:           cols_b.append(C["green"])

        x = np.arange(len(inds))
        bars = ax1.bar(x, vsim, color=cols_b, width=0.5,
                       edgecolor="white", linewidth=1.2, zorder=3)
        for i,s in enumerate(seuils):
            if s:
                ax1.plot([i-0.28,i+0.28],[s,s],
                         color="#333333", lw=2.0, ls="--", zorder=4)
        for bar, v in zip(bars, vsim):
            ax1.text(bar.get_x()+bar.get_width()/2,
                     bar.get_height()+max(vsim)*0.025,
                     f"{v:.3f}", ha="center", va="bottom",
                     fontsize=9, fontweight="bold", color="#111111")
        ax1.set_xticks(x); ax1.set_xticklabels(inds, fontsize=9.5)
        ax1.tick_params(axis="y", labelsize=8.5, colors="#555555")
        ax1.yaxis.grid(True, color=C["plot_grid"], ls="--", alpha=0.9)
        ax1.set_axisbelow(True)
        for sp in ax1.spines.values(): sp.set_color("#E0E0E0")
        ax1.set_title("Indicateurs vs Seuils",
                      color=C["txt"], fontsize=10, fontweight="bold", pad=8)
        leg = [mpatches.Patch(color=C["green"], label="✓ Normal"),
               mpatches.Patch(color=C["yellow"],label="⚠ Limite"),
               mpatches.Patch(color=C["red"],   label="✗ Critique")]
        ax1.legend(handles=leg, fontsize=7.5, loc="upper right",
                   facecolor="white", edgecolor="#DDDDDD")

        # --- 2 : Score par dimension (barres horizontales)
        ax2 = fig_s.add_subplot(gs[1])
        ax2.set_facecolor(C["plot_bg"])
        dims    = ["Occupation ρ\n(max 30 pts)",
                   "Abandon Pa\n(max 40 pts)",
                   "Attente Wq\n(max 20 pts)",
                   "Little\n(max 10 pts)"]
        pen_rho = min(30, 30*max(0,res.rho_moy-0.85)/0.15)
        pen_pa  = min(40, 40*max(0,res.pa_moy/0.10-1)) if res.pa_moy>0.10 else 0
        pen_wq  = min(20, 20*max(0,(res.wq_moy-3.0)/3.0)) if res.wq_moy>3.0 else 0
        pen_lit = min(10, 10*res.erreur_little_pct/5.0) if res.erreur_little_pct>5 else 0
        maxv    = [30,40,20,10]
        scores  = [max(0,m-p) for m,p in zip(maxv,[pen_rho,pen_pa,pen_wq,pen_lit])]
        pcts    = [s/m*100 for s,m in zip(scores,maxv)]
        cols_d  = [C["green"] if p>=80 else C["yellow"] if p>=50 else C["red"]
                   for p in pcts]
        y = np.arange(len(dims))
        ax2.barh(y,[100]*len(dims), color="#F5F5F5", height=0.55, zorder=1)
        ax2.barh(y, pcts, color=cols_d, height=0.55, zorder=3,
                 edgecolor="white", linewidth=1)
        for yi,(pct,sc,mx) in enumerate(zip(pcts,scores,maxv)):
            ax2.text(min(pct+2,95), yi, f"{sc:.0f}/{mx}",
                     va="center", fontsize=9, fontweight="bold",
                     color=cols_d[yi])
        ax2.set_yticks(y); ax2.set_yticklabels(dims, fontsize=8.5)
        ax2.set_xlim(0,115)
        ax2.set_xlabel("Score (%)", fontsize=9, color="#555555")
        ax2.tick_params(axis="x", labelsize=8.5, colors="#555555")
        ax2.xaxis.grid(True, color=C["plot_grid"], ls="--", alpha=0.9)
        ax2.set_axisbelow(True)
        ax2.axvline(80, color=C["green"], lw=1.4, ls=":", alpha=0.7)
        ax2.axvline(50, color=C["yellow"],lw=1.4, ls=":", alpha=0.7)
        for sp in ax2.spines.values(): sp.set_color("#E0E0E0")
        ax2.set_title("Score par dimension",
                      color=C["txt"], fontsize=10, fontweight="bold", pad=8)

        # --- 3 : Jauge linéaire score global
        ax3 = fig_s.add_subplot(gs[2])
        ax3.set_facecolor(C["card"])
        ax3.axis("off")
        # Zones colorées
        zones = [(0,50,"#FFCDD2","Critique\n0–50"),
                 (50,80,"#FFF9C4","Attention\n50–80"),
                 (80,100,"#C8E6C9","Optimal\n80–100")]
        bar_y = 0.55; bh = 0.18
        for x0,x1,zc,zlbl in zones:
            ax3.barh([bar_y],[x1-x0],left=x0,height=bh,
                     color=zc, zorder=2)
            ax3.text((x0+x1)/2, bar_y-bh*0.8, zlbl,
                     ha="center", va="top", fontsize=7,
                     color="#777777")
        # Barre du score
        ax3.barh([bar_y],[score_val],height=bh*0.55,
                 color=col_score, zorder=3)
        # Curseur
        ax3.plot([score_val,score_val],
                 [bar_y-bh*0.8, bar_y+bh*0.8],
                 color="#111111", lw=3, zorder=5)
        ax3.text(score_val, bar_y+bh*1.1,
                 f"{score_val:.0f}",
                 ha="center", va="bottom",
                 fontsize=20, fontweight="bold", color=col_score)
        # Seuils
        for sv in (50, 80):
            ax3.plot([sv,sv],[bar_y-bh*1.2,bar_y+bh*1.2],
                     color="#AAAAAA", lw=1.2, ls="--", zorder=4)
        ax3.set_xlim(-2, 108)
        ax3.set_ylim(0, 1.3)
        ax3.set_title("Score global /100",
                      color=C["txt"], fontsize=10, fontweight="bold",
                      pad=8)

        fig_s.suptitle(
            f"Analyse Qualité de Service  ·  λ={p['lambda_']}  "
            f"μ={p['mu']}  θ={p['theta']}  K={p['K']}  N={p['N_sim']}",
            color=C["txt2"], fontsize=8.5, y=0.98)

        frm_charts = tk.Frame(self._score_content, bg=C["bg"],
                              highlightthickness=1,
                              highlightbackground=C["border"])
        frm_charts.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0,10))
        cv = FigureCanvasTkAgg(fig_s, frm_charts)
        cv.draw()
        cv.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        # ── Alertes compactes ─────────────────────────────────────
        if an.alertes or an.recommandations:
            al_frm = tk.Frame(self._score_content, bg=C["bg"])
            al_frm.pack(fill=tk.X, padx=20, pady=(0,12))
            for a in an.alertes:
                tk.Label(al_frm, text=f"  ✗  {a}",
                         font=F["small"], bg=C["red_bg"], fg=C["red"],
                         anchor="w").pack(fill=tk.X, pady=1, padx=2)
            for r in an.recommandations:
                tk.Label(al_frm, text=f"  →  {r}",
                         font=F["small"], bg=C["yellow_bg"], fg=C["txt2"],
                         anchor="w").pack(fill=tk.X, pady=1, padx=2)

    # ══════════════════════════════════════════════════════════════
    #  PAGE — GRAPHIQUES
    # ══════════════════════════════════════════════════════════════
    def _build_page_graphiques(self, parent):
        page = tk.Frame(parent, bg=C["bg"])
        self._page_header(page, "📈  Visualisation Graphique",
                          "Histogrammes annotés + nuages de points — N réalisations Monte Carlo",
                          C["green"])

        # Barre d'export
        dl = tk.Frame(page, bg=C["card"])
        dl.pack(fill=tk.X)
        tk.Frame(dl, bg=C["border"], height=1).pack(fill=tk.X)
        dl_inner = tk.Frame(dl, bg=C["card"])
        dl_inner.pack(fill=tk.X, padx=14, pady=6)
        tk.Label(dl_inner, text="Exporter :", font=F["small"],
                 bg=C["card"], fg=C["txt3"]).pack(side=tk.LEFT, padx=(0,10))
        self.btn_dl_png = FlatButton(
            dl_inner, "💾  PNG (200 dpi)", self._dl_png,
            C["btn_ok"], C["btn_ok_h"], width=180, height=30)
        self.btn_dl_png.pack(side=tk.LEFT, padx=4)
        self.btn_dl_pdf = FlatButton(
            dl_inner, "📄  PDF vectoriel", self._dl_pdf,
            C["btn_dl"], C["btn_dl_h"],
            fg="#FFFFFF", width=165, height=30)
        self.btn_dl_pdf.pack(side=tk.LEFT, padx=4)
        self.btn_dl_all = FlatButton(
            dl_inner, "📦  Tous les graphiques", self._dl_all,
            "#424242", "#505050", fg="#CCCCCC", width=195, height=30)
        self.btn_dl_all.pack(side=tk.LEFT, padx=4)

        # Notebook stylisé
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("G.TNotebook", background=C["bg"], borderwidth=0)
        style.configure("G.TNotebook.Tab",
                        background=C["border2"],
                        foreground=C["txt2"],
                        font=F["body"],
                        padding=[14, 7])
        style.map("G.TNotebook.Tab",
                  background=[("selected", C["nav_bg"])],
                  foreground=[("selected", "#FFFFFF")])

        self.nb = ttk.Notebook(page, style="G.TNotebook")
        self.nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        # Placeholder
        self._graph_ph = tk.Frame(page, bg=C["card"],
                                   highlightthickness=1,
                                   highlightbackground=C["border"])
        self._graph_ph.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        tk.Label(self._graph_ph,
                 text="📈\n\nLancez une simulation pour afficher\nles histogrammes et nuages de points.",
                 font=("Segoe UI",14), bg=C["card"],
                 fg=C["txt3"], justify=tk.CENTER).pack(expand=True)
        self.nb.pack_forget()

        return page

    def _build_graph_tabs(self):
        for tab in self.nb.tabs():
            self.nb.forget(tab)
        self._figs = {}
        self._graph_ph.pack_forget()
        self.nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        tabs = [
            ("📊  4 Distributions",  self._tab_distributions),
            ("⏱   Wq & W",           self._tab_wq_w),
            ("⚡  ρ vs Pa",           self._tab_rho_pa),
            ("🔗  Loi de Little",     self._tab_little),
        ]
        for label, fn in tabs:
            frm = tk.Frame(self.nb, bg=C["bg"])
            self.nb.add(frm, text=f"  {label}  ")
            fn(frm)

    # ══════════════════════════════════════════════════════════════
    #  PAGE — JOURNAL
    # ══════════════════════════════════════════════════════════════
    def _build_page_journal(self, parent):
        page = tk.Frame(parent, bg=C["bg"])
        self._page_header(page, "📋  Journal d'Exécution",
                          "Historique des opérations et messages système",
                          C["red"])
        outer = tk.Frame(page, bg=C["bg"])
        outer.pack(fill=tk.BOTH, expand=True, padx=20, pady=12)
        ctrl = tk.Frame(outer, bg=C["bg"])
        ctrl.pack(fill=tk.X, pady=(0,6))
        tk.Label(ctrl, text="Journal de simulation",
                 font=F["head"], bg=C["bg"], fg=C["txt"]).pack(side=tk.LEFT)
        self.btn_clear_log = FlatButton(
            ctrl, "🗑  Effacer", self._clear_log,
            "#333333", "#444444", fg="#AAAAAA",
            width=110, height=30)
        self.btn_clear_log.pack(side=tk.RIGHT)

        # Zone de log
        log_out = tk.Frame(outer, bg=C["shadow"])
        log_out.pack(fill=tk.BOTH, expand=True)
        log_in  = tk.Frame(log_out, bg=C["log_bg"])
        log_in.pack(fill=tk.BOTH, expand=True, padx=(0,3), pady=(0,3))
        self.log = scrolledtext.ScrolledText(
            log_in, font=("Consolas", 10),
            bg=C["log_bg"], fg="#C8C8C8",
            insertbackground="#FFFFFF",
            selectbackground="#1E1E1E",
            relief=tk.FLAT, wrap=tk.WORD)
        self.log.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.log.tag_config("ok",   foreground="#4EC994")
        self.log.tag_config("warn", foreground="#FFD070")
        self.log.tag_config("err",  foreground="#F47070")
        self.log.tag_config("info", foreground="#7EC8E3")
        self.log.tag_config("rec",  foreground="#DCDCAA")
        self._log("Simulateur prêt — configurez les paramètres puis lancez.", "info")
        return page

    def _clear_log(self):
        self.log.delete("1.0", tk.END)

    # ══════════════════════════════════════════════════════════════
    #  HELPERS LOGIQUE
    # ══════════════════════════════════════════════════════════════
    def _rho_live(self, *_):
        try:
            rho = self.var_lambda.get() / self.var_mu.get()
            if rho >= 0.85:
                col, txt = C["red"],    "Charge critique"
            elif rho >= 0.7:
                col, txt = C["yellow"], "Charge élevée"
            else:
                col, txt = C["green"],  "Système stable"
            self.lbl_rho.configure(text=f"{rho:.3f}", fg=col)
            self.lbl_rho_status.configure(text=txt, fg=col)
        except Exception:
            pass

    def _update_recap(self, *_):
        try:
            rho   = self.var_lambda.get() / self.var_mu.get()
            theta = self.var_theta.get()
            if rho >= 1.0 and theta == 0.0:
                t = f"ρ = {rho:.3f}  ·  ⚠  INSTABLE (θ=0)"
                c = C["red"]
            elif rho >= 0.85:
                t = f"ρ = {rho:.3f}  ·  ⚡  Charge ÉLEVÉE"
                c = C["yellow"]
            else:
                t = f"ρ = {rho:.3f}  ·  ✓  Système STABLE"
                c = C["green"]
            self.lbl_recap_rho.configure(text=t, fg=c)
        except Exception:
            pass

    def _log(self, msg, tag="info"):
        h = datetime.now().strftime("%H:%M:%S")
        self.log.insert(tk.END, f"[{h}]  {msg}\n", tag)
        self.log.see(tk.END)

    # ══════════════════════════════════════════════════════════════
    #  SIMULATION
    # ══════════════════════════════════════════════════════════════
    def _lancer(self):
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        p = dict(
            lambda_=self.var_lambda.get(), mu=self.var_mu.get(),
            theta=self.var_theta.get(),    K=self.var_K.get(),
            N_sim=self.var_nsim.get(),      T_max=self.var_tmax.get())
        self._log(
            f"Lancement — λ={p['lambda_']}  μ={p['mu']}  θ={p['theta']}  "
            f"K={p['K']}  N_sim={p['N_sim']}  T_max={p['T_max']}", "info")
        t0 = time.time()
        try:
            vecs = {"wq":[],"lq":[],"rho":[],"pa":[],"w":[]}
            N = p["N_sim"]
            for i in range(1, N+1):
                r = simuler_une_realisation(
                    lambda_=p["lambda_"], mu=p["mu"],
                    theta=p["theta"],     K=p["K"],
                    T_max=p["T_max"])
                vecs["wq"].append(r.wq); vecs["lq"].append(r.lq)
                vecs["rho"].append(r.rho); vecs["pa"].append(r.pa)
                vecs["w"].append(r.w)
                if i % 50 == 0:
                    pct = i / N * 100
                    self.after(0, lambda i=i, pct=pct: (
                        self.var_prog.set(f"{i}/{N} réalisations…"),
                        self.prog_bar.set(pct)
                    ))
            self.after(0, lambda: (
                self.var_prog.set(""),
                self.prog_bar.reset()
            ))

            res     = monte_carlo(**p, verbose=False)
            analyse = analyser_qualite(res)
            th      = calculer_valeurs_theoriques(p["lambda_"], p["mu"])

            self._res=res; self._analyse=analyse
            self._th=th;   self._params=p; self._raw=vecs

            duree = time.time() - t0
            self.after(0, lambda: self._afficher(res, analyse, th, p))
            tag = {"OK":"ok","ATTENTION":"warn","CRITIQUE":"err"
                   }.get(analyse.statut, "info")
            self._log(
                f"Terminé en {duree:.2f}s  —  Score : {analyse.score:.0f}/100"
                f"  [{analyse.statut}]", tag)
            for a in analyse.alertes:
                self._log(f"  ⚠  {a}", "warn")
            for r in analyse.recommandations:
                self._log(f"  →  {r}", "rec")
        except ValueError as e:
            self._log(f"[ERREUR paramètre] {e}", "err")
        except Exception  as e:
            self._log(f"[ERREUR] {e}", "err")

    def _afficher(self, res, analyse, th, p):
        stb  = th.get("stable", False)
        data = [
            (f"{res.wq_moy:.4f}   IC [{res.wq_ic[0]:.3f} — {res.wq_ic[1]:.3f}]",
             f"{th['Wq_th']:.4f}" if stb else "instable"),
            (f"{res.lq_moy:.4f}   IC [{res.lq_ic[0]:.3f} — {res.lq_ic[1]:.3f}]",
             f"{th['Lq_th']:.4f}" if stb else "instable"),
            (f"{res.rho_moy:.4f}   IC [{res.rho_ic[0]:.3f} — {res.rho_ic[1]:.3f}]",
             f"{th['rho']:.4f}" if stb else f"{p['lambda_']/p['mu']:.3f}"),
            (f"{res.pa_moy:.4f}   ({res.pa_moy*100:.1f}%)", "n/a"),
            (f"{res.w_moy:.4f}   IC [{res.w_ic[0]:.3f} — {res.w_ic[1]:.3f}]",
             f"{th['W_th']:.4f}" if stb else "instable"),
        ]
        flash_col = {"OK":C["green"],"ATTENTION":C["yellow"],"CRITIQUE":C["red"]
                     }.get(analyse.statut, C["yellow"])
        for carte,(sim,the) in zip(self.cartes, data):
            carte.set_sim(sim)
            carte.set_th(the)
            carte.flash(flash_col)

        self.var_score.set(f"{analyse.score:.0f} / 100")
        self.var_statut.set(f"● {analyse.statut}")
        self.var_little.set(f"écart = {res.erreur_little_pct:.2f}%")
        col_stat = {"OK":C["green"],"ATTENTION":C["yellow"],"CRITIQUE":C["red"]
                    }.get(analyse.statut, C["txt2"])
        self.lbl_statut.configure(fg=col_stat)

        # Alertes
        for w in self.frm_alertes.winfo_children():
            w.destroy()
        if not analyse.alertes and not analyse.recommandations:
            tk.Label(self.frm_alertes,
                     text="  ✓  Qualité de service nominale — aucune alerte.",
                     font=F["small"], bg=C["card"],
                     fg=C["green"]).pack(anchor="w", pady=6)
        for a in analyse.alertes:
            tk.Label(self.frm_alertes, text=f"  ✗  {a}",
                     font=F["small"], bg=C["red_bg"], fg=C["red"],
                     anchor="w", wraplength=720).pack(fill=tk.X, pady=1, padx=2)
        for r in analyse.recommandations:
            tk.Label(self.frm_alertes, text=f"  →  {r}",
                     font=F["small"], bg=C["yellow_bg"], fg=C["txt2"],
                     anchor="w", wraplength=720).pack(fill=tk.X, pady=1, padx=2)

        self._build_score_content()
        self._build_graph_tabs()
        self.btn_graph_nav.configure(state="normal")
        self.btn_score_nav.configure(state="normal")

    # ══════════════════════════════════════════════════════════════
    #  MATPLOTLIB — UTILITAIRES
    # ══════════════════════════════════════════════════════════════
    def _embed(self, fig, parent, key):
        self._figs[key] = fig
        cv = FigureCanvasTkAgg(fig, master=parent)
        cv.draw()
        cv.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        tbf = tk.Frame(parent, bg=C["border2"])
        tbf.pack(fill=tk.X)
        tb = NavigationToolbar2Tk(cv, tbf)
        tb.config(background=C["border2"])
        for ch in tb.winfo_children():
            try: ch.config(background=C["border2"])
            except Exception: pass
        tb.update()

    def _ax_style(self, ax, xlabel="", ylabel="", title=""):
        ax.set_facecolor(C["plot_bg"])
        for sp in ax.spines.values():
            sp.set_color("#E8E8E8")
        ax.tick_params(colors="#555555", labelsize=9)
        ax.xaxis.grid(True, color=C["plot_grid"],
                      linestyle="--", alpha=0.9, zorder=0)
        ax.yaxis.grid(True, color=C["plot_grid"],
                      linestyle="--", alpha=0.9, zorder=0)
        ax.set_axisbelow(True)
        if xlabel:
            ax.set_xlabel(xlabel, color="#555555", fontsize=9.5)
        if ylabel:
            ax.set_ylabel(ylabel, color="#555555", fontsize=9.5)
        if title:
            ax.set_title(title, color="#111111",
                         fontsize=10.5, fontweight="bold", pad=10)

    def _histo(self, ax, data, color, bins=30,
               xlabel="", ylabel="Nombre de réalisations",
               title="", th_val=None, th_label="",
               seuil=None, seuil_label="", note=""):
        arr  = np.array(data, dtype=float)
        moy  = arr.mean()
        p025 = np.percentile(arr, 2.5)
        p975 = np.percentile(arr, 97.5)

        counts, edges, _ = ax.hist(
            arr, bins=bins, color=color, alpha=0.45,
            edgecolor="white", linewidth=0.8, zorder=3)

        if HAS_SCIPY and len(np.unique(arr)) > 5:
            try:
                kde   = sp_stats.gaussian_kde(arr)
                kx    = np.linspace(arr.min(), arr.max(), 300)
                ky    = kde(kx) * len(arr) * (edges[1]-edges[0])
                ax.plot(kx, ky, color=color, lw=2.5, zorder=5)
            except Exception:
                pass

        # Zone IC 95%
        ax.axvspan(p025, p975, color=color, alpha=0.08, zorder=2,
                   label=f"IC 95% [{p025:.3f} — {p975:.3f}]")
        ax.axvline(p025, color=color, lw=0.9, ls="--", alpha=0.4, zorder=4)
        ax.axvline(p975, color=color, lw=0.9, ls="--", alpha=0.4, zorder=4)

        # Moyenne
        ymax = ax.get_ylim()[1] if ax.get_ylim()[1] > 0 else 1
        ax.axvline(moy, color="#111111", lw=2.2, zorder=6,
                   label=f"Moyenne = {moy:.4f}")
        ax.text(moy, ymax*0.88, f" {moy:.4f}",
                color="#111111", fontsize=9, fontweight="bold", va="top")

        if th_val is not None:
            ax.axvline(th_val, color=C["green"], lw=2.0, ls="--",
                       zorder=6, label=f"{th_label} = {th_val:.4f}")

        if seuil is not None:
            ax.axvline(seuil, color=C["red"], lw=2.0, ls=":",
                       zorder=6, label=seuil_label)
            if moy > seuil:
                xr = ax.get_xlim()[1]
                ax.axvspan(seuil, min(xr, arr.max()*1.1),
                           color=C["red"], alpha=0.05, zorder=1)

        self._ax_style(ax, xlabel=xlabel, ylabel=ylabel, title=title)
        ax.legend(fontsize=8, facecolor="white", edgecolor="#DDDDDD",
                  labelcolor="#333333", framealpha=0.95, loc="upper right")
        if note:
            ax.text(0.02, 0.03, note, transform=ax.transAxes,
                    fontsize=7.5, color="#999999", va="bottom")

    # ══════════════════════════════════════════════════════════════
    #  ONGLET 1 — 4 Histogrammes
    # ══════════════════════════════════════════════════════════════
    def _tab_distributions(self, parent):
        raw = self._raw; th = self._th; stb = th.get("stable", False)
        fig = Figure(figsize=(11.2, 5.8), facecolor=C["bg"])
        fig.subplots_adjust(hspace=0.50, wspace=0.28,
                            left=0.07, right=0.97,
                            top=0.91, bottom=0.10)
        specs = [
            (1, raw["wq"],  C["bar_wq"], "Wq (ut)",
             "Wq — Temps d'attente en file",
             th.get("Wq_th") if stb else None, "Wq_th",
             3.0, "Seuil = 3 ut",
             "Plus Wq est faible, mieux le service est perçu"),
            (2, raw["lq"],  C["bar_lq"], "Lq (clients)",
             "Lq — Longueur de la file",
             th.get("Lq_th") if stb else None, "Lq_th",
             None, "", "Nombre moyen de clients en attente"),
            (3, raw["rho"], C["bar_rho"], "ρ",
             "ρ — Occupation du serveur",
             th.get("rho") if stb else None, "ρ_th",
             0.85, "Seuil ρ = 0.85",
             "Au-dessus de 0.85 : risque de saturation"),
            (4, [v*100 for v in raw["pa"]], C["bar_pa"],
             "Pa (%)", "Pa — Taux d'abandon (%)",
             None, "", 10.0, "Seuil Pa = 10%",
             "Proportion de clients ayant abandonné"),
        ]
        for pos,data,col,xlabel,title,tv,tl,s,sl,note in specs:
            ax = fig.add_subplot(2, 2, pos)
            self._histo(ax, data, col, xlabel=xlabel, title=title,
                        th_val=tv, th_label=tl,
                        seuil=s, seuil_label=sl, note=note)
        fig.suptitle(
            f"Distributions Monte Carlo  —  N={len(raw['wq'])} réalisations  "
            "·  Zone = IC 95%  ·  Noir = moyenne  ·  Vert = théorique",
            color=C["txt"], fontsize=10, fontweight="bold")
        self._embed(fig, parent, "distributions")

    # ══════════════════════════════════════════════════════════════
    #  ONGLET 2 — Wq & W
    # ══════════════════════════════════════════════════════════════
    def _tab_wq_w(self, parent):
        raw=self._raw; res=self._res; th=self._th; stb=th.get("stable",False)
        fig = Figure(figsize=(11.2, 5.5), facecolor=C["bg"])
        fig.subplots_adjust(wspace=0.28, left=0.07, right=0.97,
                            top=0.88, bottom=0.12)
        ax1 = fig.add_subplot(1, 2, 1)
        self._histo(ax1, raw["wq"], C["bar_wq"],
                    xlabel="Wq (unités de temps)",
                    ylabel="Nombre de réalisations",
                    title="Wq — Temps d'attente en file",
                    th_val=th.get("Wq_th") if stb else None,
                    th_label="Wq théorique M/M/1",
                    seuil=3.0, seuil_label="Seuil qualité = 3 ut",
                    note="Wq élevé → clients mécontents")
        ax2 = fig.add_subplot(1, 2, 2)
        self._histo(ax2, raw["w"], C["bar_w"],
                    xlabel="W (unités de temps)",
                    ylabel="Nombre de réalisations",
                    title="W — Temps total dans le système",
                    th_val=th.get("W_th") if stb else None,
                    th_label="W théorique M/M/1",
                    note="W = Wq + temps de service (1/μ)")
        # Flèche IC 95%
        for ax, ic in [(ax1, res.wq_ic), (ax2, res.w_ic)]:
            ymax = ax.get_ylim()[1]
            ax.annotate("", xy=(ic[0], ymax*0.10),
                        xytext=(ic[1], ymax*0.10),
                        arrowprops=dict(arrowstyle="<->",
                                        color=C["red"], lw=2.0))
            ax.text((ic[0]+ic[1])/2, ymax*0.16,
                    f"IC 95% [{ic[0]:.3f} — {ic[1]:.3f}]",
                    ha="center", color=C["red"],
                    fontsize=8.5, fontweight="bold")
        fig.suptitle("Wq & W  ·  KDE + zone IC 95% + valeur théorique M/M/1",
                     color=C["txt"], fontsize=10, fontweight="bold")
        self._embed(fig, parent, "wq_w")

    # ══════════════════════════════════════════════════════════════
    #  ONGLET 3 — ρ histo + Nuage ρ vs Pa
    # ══════════════════════════════════════════════════════════════
    def _tab_rho_pa(self, parent):
        raw=self._raw; res=self._res; th=self._th; stb=th.get("stable",False)
        fig = Figure(figsize=(11.2, 5.5), facecolor=C["bg"])
        fig.subplots_adjust(wspace=0.30, left=0.07, right=0.97,
                            top=0.88, bottom=0.12)
        ax1 = fig.add_subplot(1, 2, 1)
        self._histo(ax1, raw["rho"], C["bar_rho"],
                    xlabel="ρ", ylabel="Nombre de réalisations",
                    title="Distribution de ρ",
                    th_val=th.get("rho") if stb else None,
                    th_label="ρ théorique (λ/μ)",
                    seuil=0.85, seuil_label="Seuil critique ρ = 0.85",
                    note="ρ > 0.85 : risque de saturation du serveur")

        ax2 = fig.add_subplot(1, 2, 2)
        rho_arr = np.array(raw["rho"])
        pa_arr  = np.array(raw["pa"]) * 100
        cols_pts = np.where(pa_arr>10, C["red"],
                   np.where(pa_arr>5, C["yellow"], C["green"]))
        ax2.scatter(rho_arr, pa_arr, c=cols_pts, s=18,
                    alpha=0.40, edgecolors="none", zorder=3)
        ax2.axvline(res.rho_moy, color="#333333", lw=1.8, ls="--", zorder=5,
                    label=f"ρ̄ = {res.rho_moy:.3f}")
        ax2.axhline(res.pa_moy*100, color="#333333", lw=1.8, ls="-.", zorder=5,
                    label=f"P̄a = {res.pa_moy*100:.1f}%")
        ax2.axvline(0.85, color=C["red"], lw=1.6, ls=":", zorder=4)
        ax2.axhline(10.0, color=C["red"], lw=1.6, ls=":", zorder=4)
        ylim_t = max(pa_arr.max()*1.15, 13)
        ax2.text(0.87, ylim_t*0.95, "Zone\ncritique",
                 color=C["red"], fontsize=8, ha="left", va="top",
                 style="italic")
        patches = [
            mpatches.Patch(color=C["green"],  label="Pa < 5%  ✓"),
            mpatches.Patch(color=C["yellow"], label="Pa 5–10%  ⚠"),
            mpatches.Patch(color=C["red"],    label="Pa > 10%  ✗"),
        ]
        ax2.legend(handles=patches, fontsize=8.5,
                   facecolor="white", edgecolor="#DDDDDD", framealpha=0.95)
        self._ax_style(ax2,
                       xlabel="ρ — Taux d'occupation",
                       ylabel="Pa (%) — Taux d'abandon",
                       title="Nuage de points : ρ  vs  Pa")
        fig.suptitle(
            "ρ & Pa  ·  Chaque point = 1 réalisation  "
            "·  Couleur = criticité  ·  Lignes = moyennes",
            color=C["txt"], fontsize=10, fontweight="bold")
        self._embed(fig, parent, "rho_pa")

    # ══════════════════════════════════════════════════════════════
    #  ONGLET 4 — Loi de Little
    # ══════════════════════════════════════════════════════════════
    def _tab_little(self, parent):
        raw=self._raw; res=self._res; p=self._params
        fig = Figure(figsize=(11.2, 5.5), facecolor=C["bg"])
        fig.subplots_adjust(wspace=0.30, left=0.07, right=0.97,
                            top=0.88, bottom=0.12)

        lq_arr  = np.array(raw["lq"])
        wq_arr  = np.array(raw["wq"])
        pa_arr  = np.array(raw["pa"])
        lam_eff = p["lambda_"] * (1.0 - pa_arr)
        lq_lit  = lam_eff * wq_arr
        ecarts  = np.abs(lq_arr-lq_lit) / np.maximum(lq_arr, 1e-9) * 100
        cols_pts = np.where(ecarts>10, C["red"],
                   np.where(ecarts>5,  C["yellow"], C["green"]))

        ax1 = fig.add_subplot(1, 2, 1)
        ax1.scatter(lq_lit, lq_arr, c=cols_pts, s=18,
                    alpha=0.40, edgecolors="none", zorder=3)
        vmax = max(float(lq_arr.max()), float(lq_lit.max())) * 1.22 + 0.05
        xs   = np.linspace(0, vmax, 200)
        ax1.fill_between(xs, xs*0.95, xs*1.05,
                         color=C["green"], alpha=0.10,
                         label="Zone ±5%")
        ax1.plot(xs, xs, color=C["green"], ls="--", lw=2.2,
                 label="Idéal : Lq_sim = Lq_Little", zorder=4)
        lq_lit_moy = p["lambda_"] * (1-res.pa_moy) * res.wq_moy
        ax1.scatter([lq_lit_moy],[res.lq_moy],
                    s=160, color=C["yellow"],
                    edgecolors="#333333", linewidths=2.5,
                    zorder=6,
                    label=f"Moy. (écart {res.erreur_little_pct:.2f}%)")
        ax1.annotate(
            f"Écart = {res.erreur_little_pct:.2f}%",
            xy=(lq_lit_moy, res.lq_moy),
            xytext=(lq_lit_moy + vmax*0.12, res.lq_moy + vmax*0.10),
            fontsize=9, color="#333333",
            arrowprops=dict(arrowstyle="->", color="#555555", lw=1.5),
            bbox=dict(boxstyle="round,pad=0.3", fc="white",
                      ec="#CCCCCC", alpha=0.9))
        ax1.set_xlim(0, vmax); ax1.set_ylim(0, vmax)
        self._ax_style(ax1,
                       xlabel="Lq_Little = λ_eff × Wq",
                       ylabel="Lq simulé (Monte Carlo)",
                       title="Loi de Little : Lq sim vs Lq prédit")
        ax1.legend(fontsize=8.5, facecolor="white",
                   edgecolor="#DDDDDD", framealpha=0.95)
        ax1.text(0.02, 0.03,
                 "Point proche diagonale → Little vérifié",
                 transform=ax1.transAxes,
                 fontsize=7.5, color="#999999", va="bottom")

        ax2 = fig.add_subplot(1, 2, 2)
        self._histo(ax2, ecarts, "#7B1FA2", bins=28,
                    xlabel="Écart relatif (%)",
                    ylabel="Nombre de réalisations",
                    title="Distribution des écarts à Little",
                    seuil=5.0, seuil_label="Seuil acceptable = 5%",
                    note="Majorité < 5% → convergence correcte")
        fig.suptitle(
            "Validation — Loi de Little  Lq = λ_eff × Wq  "
            "·  Vert = zone ±5%  ·  Jaune = moyenne simulée",
            color=C["txt"], fontsize=10, fontweight="bold")
        self._embed(fig, parent, "little")

    # ══════════════════════════════════════════════════════════════
    #  TÉLÉCHARGEMENT
    # ══════════════════════════════════════════════════════════════
    def _fig_active(self):
        try:
            idx  = self.nb.index(self.nb.select())
            keys = ["distributions","wq_w","rho_pa","little"]
            return self._figs.get(keys[idx])
        except Exception:
            return None

    def _dl_png(self):
        fig = self._fig_active()
        if not fig:
            messagebox.showwarning("Aucun graphique",
                                   "Lancez d'abord une simulation.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".png", title="Enregistrer en PNG",
            filetypes=[("PNG","*.png"),("Tous","*.*")],
            initialfile=f"mm1_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        if path:
            fig.savefig(path, dpi=200, bbox_inches="tight",
                        facecolor=fig.get_facecolor())
            messagebox.showinfo("✓", f"PNG sauvegardé :\n{path}")
            self._log(f"PNG : {path}", "ok")

    def _dl_pdf(self):
        fig = self._fig_active()
        if not fig:
            messagebox.showwarning("Aucun graphique",
                                   "Lancez d'abord une simulation.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".pdf", title="Enregistrer en PDF",
            filetypes=[("PDF","*.pdf"),("Tous","*.*")],
            initialfile=f"mm1_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf")
        if path:
            fig.savefig(path, bbox_inches="tight",
                        facecolor=fig.get_facecolor())
            messagebox.showinfo("✓", f"PDF sauvegardé :\n{path}")
            self._log(f"PDF : {path}", "ok")

    def _dl_all(self):
        if not self._figs:
            messagebox.showwarning("Aucun graphique",
                                   "Lancez d'abord une simulation.")
            return
        folder = filedialog.askdirectory(title="Dossier de destination")
        if not folder:
            return
        ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
        noms = {"distributions":"distributions","wq_w":"wq_w",
                "rho_pa":"rho_pa","little":"little"}
        saved = []
        for key, fig in self._figs.items():
            path = os.path.join(folder,
                                f"mm1_{noms.get(key,key)}_{ts}.png")
            fig.savefig(path, dpi=200, bbox_inches="tight",
                        facecolor=fig.get_facecolor())
            saved.append(path)
        messagebox.showinfo("✓", f"{len(saved)} graphique(s) dans :\n{folder}")
        self._log(f"{len(saved)} graphiques → {folder}", "ok")

    # ══════════════════════════════════════════════════════════════
    #  RESET
    # ══════════════════════════════════════════════════════════════
    def _reinit(self):
        self.var_lambda.set(0.8); self.var_mu.set(1.0)
        self.var_theta.set(0.2);  self.var_K.set(10)
        self.var_nsim.set(1000);  self.var_tmax.set(200.0)
        for c in self.cartes:
            c.reset()
        self.var_score.set("—")
        self.var_statut.set("En attente")
        self.var_little.set("—")
        self.lbl_statut.configure(fg=C["txt2"])
        self.btn_graph_nav.configure(state="disabled")
        self.btn_score_nav.configure(state="disabled")
        self._res=None; self._figs={}; self._raw={}
        self.nb.pack_forget()
        self._graph_ph.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        self._score_content.pack_forget()
        self._score_ph.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        for w in self.frm_alertes.winfo_children():
            w.destroy()
        tk.Label(self.frm_alertes,
                 text="  Aucune simulation lancée — les alertes apparaîtront ici.",
                 font=F["small"], bg=C["card"], fg=C["txt3"]).pack(anchor="w", pady=6)
        self.prog_bar.reset()
        self.var_prog.set("")
        self._log("Interface réinitialisée.", "info")


# ── Point d'entrée ───────────────────────────────────────────────
if __name__ == "__main__":
    app = SimulateurApp()
    app.mainloop()
