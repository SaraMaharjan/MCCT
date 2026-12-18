"""Colours and reusable widgets shared by every screen."""

import tkinter as tk
from tkinter import ttk

CREAM, YELLOW, GOLD, HOVER, OUTLINE = "#FDF9E7", "#FBF2C0", "#F4C430", "#E5B420", "#D4A017"
WHITE, DARK, MUTED, BORDER = "#FFFFFF", "#2C2C2C", "#6E6A5F", "#E6DEC3"
GREEN, RED, PINK, ORANGE, BLUE = "#2E8B57", "#D9534F", "#F5D0C5", "#D9822B", "#2F6FAD"

STATUS_COLORS = {"Pending": "#FFF1D6", "Confirmed": "#E2F1E7", "In Progress": "#DDEBF7",
                 "Completed": "#FFFFFF", "Cancelled": "#F8E1DE", "Active": "#FFFFFF",
                 "Awaiting Approval": "#FFF1D6", "Suspended": "#F8E1DE"}


def font(size, bold=False):
    return ("Segoe UI", size, "bold" if bold else "normal")


def setup_style():
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Treeview", background=WHITE, fieldbackground=WHITE, foreground=DARK,
                    rowheight=30, font=font(9), borderwidth=0)
    style.configure("Treeview.Heading", background=DARK, foreground=GOLD,
                    font=font(9, True), relief="flat", padding=6)
    style.map("Treeview.Heading", background=[("active", DARK)])
    style.map("Treeview", background=[("selected", GOLD)], foreground=[("selected", DARK)])
    style.configure("TCombobox", fieldbackground=CREAM, background=CREAM, bordercolor=BORDER,
                    lightcolor=BORDER, darkcolor=BORDER, arrowsize=14)
    style.map("TCombobox", fieldbackground=[("readonly", CREAM)])


def label(parent, text, size=10, bold=False, bg=WHITE, fg=DARK, face=None, width=0, **pack):
    widget = tk.Label(parent, text=text, font=face or font(size, bold), bg=bg, fg=fg,
                      width=width, justify="left")
    if width:
        widget.config(anchor="w")
    widget.pack(**pack)
    return widget


def entry(parent, text="", size=10, ipady=5, show="", width=20, **pack):
    widget = tk.Entry(parent, font=font(size), bg=CREAM, relief="flat", show=show, width=width,
                      highlightthickness=1, highlightbackground=BORDER, highlightcolor=OUTLINE)
    widget.insert(0, text)
    widget.pack(ipady=ipady, **pack)
    return widget


def combo(parent, values, current="", editable=False, width=20, **pack):
    widget = ttk.Combobox(parent, values=list(values), width=width, font=font(10),
                          state="normal" if editable else "readonly")
    widget.set(current)
    widget.pack(ipady=3, **pack)
    return widget


def button(parent, text, command, size=10, bold=True, bg=GOLD, fg=DARK, active=HOVER, **options):
    widget = tk.Button(parent, text=text, command=command, font=font(size, bold), bg=bg, fg=fg,
                       activebackground=active, activeforeground=fg, relief="flat", bd=0,
                       cursor="hand2", **options)
    widget.bind("<Enter>", lambda _: widget.config(bg=active))
    widget.bind("<Leave>", lambda _: widget.config(bg=getattr(widget, "base", bg)))
    return widget


def box(parent, bg=WHITE, **options):
    """A frame with a thin border (used for cards)."""
    return tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=BORDER, **options)


def checker(parent, bg=YELLOW, square=10):
    """The classic taxi chequered stripe."""
    canvas = tk.Canvas(parent, height=square * 2, bg=bg, highlightthickness=0)

    def draw(event):
        canvas.delete("all")
        for i in range(event.width // square + 1):
            y = square * (i % 2)
            canvas.create_rectangle(i * square, y, (i + 1) * square, y + square,
                                    fill=DARK, outline="")

    canvas.bind("<Configure>", draw)
    return canvas


def taxi_icon(parent, bg=YELLOW):
    c = tk.Canvas(parent, width=180, height=100, bg=bg, highlightthickness=0)
    c.create_rectangle(74, 8, 106, 22, fill=DARK, outline="")
    c.create_text(90, 15, text="TAXI", fill=GOLD, font=font(7, True))
    c.create_polygon(45, 50, 62, 22, 120, 22, 140, 50, fill=GOLD, outline=DARK, width=3)
    c.create_polygon(58, 47, 68, 29, 88, 29, 88, 47, fill=WHITE, outline=DARK, width=2)
    c.create_polygon(96, 47, 96, 29, 114, 29, 127, 47, fill=WHITE, outline=DARK, width=2)
    c.create_rectangle(18, 48, 164, 78, fill=GOLD, outline=DARK, width=3)
    for i in range(12):
        c.create_rectangle(30 + i * 10, 58 + 5 * (i % 2), 40 + i * 10, 63 + 5 * (i % 2),
                           fill=DARK, outline="")
    for x in (48, 136):
        c.create_oval(x - 16, 64, x + 16, 96, fill=DARK, outline="")
        c.create_oval(x - 6, 74, x + 6, 86, fill=BORDER, outline="")
    return c
