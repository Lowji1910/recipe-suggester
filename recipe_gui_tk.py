import json
import re
import unicodedata
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk, ImageDraw, ImageFilter
from pathlib import Path
import threading

# === Configuration ===
# Prefer dataset inside the project's data/ folder next to this script. Fall back to a couple common locations.
SCRIPT_DIR = Path(__file__).resolve().parent
PREF_PATH = SCRIPT_DIR / "data" / "ui_prefs.json"
DATA_PATHS = [
    SCRIPT_DIR / "data" / "vietnam_recipes_1000_enhanced.json",  # prefer enhanced dataset
    SCRIPT_DIR / "data" / "vietnam_recipes_1000.json",
    SCRIPT_DIR / "vietnam_recipes_1000_enhanced.json",
    SCRIPT_DIR / "vietnam_recipes_1000.json",
    Path(r"d:\\Downloads\\vietnam_recipes_1000_enhanced.json"),
    Path(r"d:\\Downloads\\vietnam_recipes_1000.json")
]
TOP_N = 20
OFFLINE_ONLY = True

def strip_accents(s: str) -> str:
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize('NFD', s)
    s = ''.join(ch for ch in s if unicodedata.category(ch) != 'Mn')
    return s

def normalize_text(s: str) -> str:
    s = (s or "").lower().strip()
    s = strip_accents(s)
    s = re.sub(r"[^\w\s]", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s

def map_loai_mon_to_group(loai: str) -> str:
    t = normalize_text(loai or "")
    if any(k in t for k in ["trang mieng", "che", "banh ngot", "dessert"]):
        return "Tráng miệng"
    if any(k in t for k in ["mon chinh", "mon nuoc", "mon kho", "mon xao", "lau", "pho", "bun", "mi", "hu tieu", "com"]):
        return "Món chính"
    if any(k in t for k in ["an vat", "khai vi", "goi", "nom", "salad", "an kem", "mon phu"]):
        return "Món phụ"
    return "Món chính"

def accent_color_for_type(group: str) -> str:
    g = (group or '').strip()
    if g == 'Tráng miệng':
        return '#db2777'  # pink-600
    if g == 'Món phụ':
        return '#0891b2'  # cyan-600
    return '#16a34a'      # green-600 for Món chính

def load_dataset(paths):
    for p in paths:
        try:
            p = Path(p)
            if p.exists():
                with p.open('r', encoding='utf-8') as f:
                    data = json.load(f)
                    return data, str(p)
        except Exception:
            continue
    # If offline-only, do not attempt any web downloads; just return None if not found
    return None, None

def match_score(recipe, provided_norm):
    ingr = recipe.get('nguyen_lieu', []) or []
    ingr_norm = [normalize_text(i) for i in ingr]
    matched = set()
    for i_idx, ing in enumerate(ingr_norm):
        for p in provided_norm:
            if p and (p in ing or ing in p):
                matched.add(i_idx)
                break
    matched_count = len(matched)
    total = max(len(ingr_norm), 1)
    score = matched_count / total
    return matched_count, total, score, ingr_norm

def rounded_rect_image(w, h, r, fill, shadow=False):
    img = Image.new("RGBA", (w, h), (0,0,0,0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([(0,0),(w-1,h-1)], radius=r, fill=fill)
    if shadow:
        shadow_img = img.copy().filter(ImageFilter.GaussianBlur(radius=6))
        bg = Image.new("RGBA", (w+12, h+12), (0,0,0,0))
        bg.paste(shadow_img, (6,6), shadow_img)
        bg.paste(img, (0,0), img)
        return bg
    return img

def glass_card_image(w, h, r, shadow=True):
    # semi-transparent white with subtle inner highlight
    base = Image.new("RGBA", (w, h), (255,255,255,0))
    draw = ImageDraw.Draw(base)
    draw.rounded_rectangle([(0,0),(w-1,h-1)], radius=r, fill=(255,255,255,180))
    # inner light at top
    highlight = Image.new("RGBA", (w-4, int(h*0.35)), (255,255,255,80))
    mask = Image.new("L", highlight.size, 0)
    ImageDraw.Draw(mask).rectangle([(0,0),(highlight.size[0],highlight.size[1])], fill=255)
    base.paste(highlight, (2,2), mask)
    if shadow:
        shadow_img = base.copy().filter(ImageFilter.GaussianBlur(radius=8))
        bg = Image.new("RGBA", (w+16, h+16), (0,0,0,0))
        bg.paste(shadow_img, (8,8), shadow_img)
        bg.paste(base, (0,0), base)
        return bg
    return base

def linear_gradient(width, height, colors):
    # colors: [(r,g,b,a), ...] vertical gradient
    img = Image.new('RGBA', (width, height), (0,0,0,0))
    draw = ImageDraw.Draw(img)
    for y in range(height):
        t = y/(height-1) if height>1 else 1
        # simple two-stop gradient
        c0, c1 = colors[0], colors[-1]
        r = int(c0[0]*(1-t) + c1[0]*t)
        g = int(c0[1]*(1-t) + c1[1]*t)
        b = int(c0[2]*(1-t) + c1[2]*t)
        a = int(c0[3]*(1-t) + c1[3]*t)
        draw.line([(0,y),(width,y)], fill=(r,g,b,a))
    return img

class RecipeRecommenderApp(tk.Tk):
    def __init__(self, dataset, dataset_path):
        super().__init__()
        self.title("Gợi ý món ăn theo nguyên liệu")
        self.geometry("920x700")
        self.minsize(780, 520)
        # theme state (persist)
        saved = None
        try:
            PREF_PATH.parent.mkdir(parents=True, exist_ok=True)
            if PREF_PATH.exists():
                with PREF_PATH.open('r', encoding='utf-8') as pf:
                    saved = json.load(pf).get('theme')
        except Exception:
            saved = None
        self.theme_mode = tk.StringVar(value=(saved or "Dark"))
        self.palette = self._palette(self.theme_mode.get())
        self.configure(bg=self.palette['bg'])

        self.attributes("-alpha", 0.0)
        self.after(10, self._fade_in, 0.0)

        self.dataset = dataset or []
        self.dataset_path = dataset_path or "(not found)"

        self.provided = []
        self.provided_norm = []
        self.region_filter = tk.StringVar(value="Toàn quốc")
        self.type_filter = tk.StringVar(value="Tất cả")
        self.last_results = []

        self.setup_styles()
        self.create_widgets()

    def setup_styles(self):
        style = ttk.Style(self)
        try:
            style.theme_use('clam')
        except Exception:
            pass
        # Entry
        style.configure('TEntry', padding=6, fieldbackground=self.palette['entry_bg'], foreground=self.palette['entry_fg'])
        # Combobox styles
        style.configure('Light.TCombobox', fieldbackground=self.palette['combo_bg'], foreground=self.palette['combo_fg'], background=self.palette['combo_bg'])
        style.map('Light.TCombobox', fieldbackground=[('readonly', self.palette['combo_bg'])], foreground=[('readonly', self.palette['combo_fg'])], background=[('active', self.palette['combo_active_bg'])])
        style.configure('Dark.TCombobox', fieldbackground=self.palette['combo_bg'], foreground=self.palette['combo_fg'], background=self.palette['combo_bg'])
        style.map('Dark.TCombobox', fieldbackground=[('readonly', self.palette['combo_bg'])], foreground=[('readonly', self.palette['combo_fg'])], background=[('active', self.palette['combo_active_bg'])])
        # Scrollbar
        style.configure('Vertical.TScrollbar', gripcount=0, background=self.palette['combo_bg'], troughcolor=self.palette['scroll_trough'])
        # generic button (for ttk widgets if used)
        style.configure('TButton', padding=6, relief='flat', background='#4a90e2', foreground='white')
        self.option_add("*Font", ("Segoe UI", 10))

        # keep a flag for choosing combobox style name
        self._combo_style_name = 'Dark.TCombobox' if self.theme_mode.get() == 'Dark' else 'Light.TCombobox'
    
    def _unique_types(self):
        vals = []
        seen = set()
        for rec in self.dataset:
            t = (rec.get('loai_mon') or '').strip()
            if not t:
                continue
            key = normalize_text(t)
            if key not in seen:
                seen.add(key)
                vals.append(t)
        vals.sort()
        return ['Tất cả'] + vals

    def _palette(self, mode: str):
        if (mode or "").lower() == "light":
            return {
                'bg': '#f5f7fb',
                'fg_title': '#1f2d3d',
                'fg_muted': '#5a6b7a',
                'fg_label': '#374151',
                'footer_fg': '#94a3b8',
                'card_title': '#0f172a',
                'card_meta1': '#334155',
                'card_meta2': '#64748b',
                'match_fg': '#0f172a',
                'hover_outline': '#e6f4f1',
                'btn_bg': '#16a085',
                'btn_bg_hover': '#10b981',
                'entry_bg': '#ffffff',
                'entry_fg': '#111827',
                'combo_bg': '#ffffff',
                'combo_fg': '#111827',
                'combo_active_bg': '#e5e7eb',
                'scroll_trough': '#e5e7eb',
            }
        return {
            'bg': '#0f172a',
            'fg_title': '#e2e8f0',
            'fg_muted': '#94a3b8',
            'fg_label': '#cbd5e1',
            'footer_fg': '#64748b',
            'card_title': '#0f172a',
            'card_meta1': '#475569',
            'card_meta2': '#64748b',
            'match_fg': '#0f172a',
            'hover_outline': '#cde3ff',
            'btn_bg': '#16a085',
            'btn_bg_hover': '#10b981',
            'entry_bg': '#1f2937',
            'entry_fg': '#e5e7eb',
            'combo_bg': '#111827',
            'combo_fg': '#e5e7eb',
            'combo_active_bg': '#1f2937',
            'scroll_trough': '#0b1220',
        }

    def create_widgets(self):
        # Top bar
        # gradient accent strip (subtle)
        strip_h = 6
        strip_img = linear_gradient(1200, strip_h, [(22,163,74,200),(8,145,178,200)])
        strip_tk = ImageTk.PhotoImage(strip_img)
        strip = tk.Label(self, image=strip_tk, bg=self.palette['bg'])
        strip.image = strip_tk
        strip.pack(fill='x', side='top')

        self.top_frame = tk.Frame(self, bg=self.palette['bg'])
        self.top_frame.pack(fill='x', padx=18, pady=(10,8))

        self.title_lbl = tk.Label(self.top_frame, text="Gợi ý món ăn", font=("Segoe UI", 19, "bold"), bg=self.palette['bg'], fg=self.palette['fg_title'])
        self.title_lbl.pack(side='left')

        # Theme toggle on right
        right_top = tk.Frame(self.top_frame, bg=self.palette['bg'])
        right_top.pack(side='right')
        self.dark_var = tk.BooleanVar(value=(self.theme_mode.get() == 'Dark'))
        toggle = ttk.Checkbutton(right_top, text="Chế độ tối", variable=self.dark_var, command=self._on_theme_toggle)
        toggle.pack(side='right', padx=6)

        # Sub header
        self.subtitle_lbl = tk.Label(self, text=f"Dataset: {self.dataset_path} — {len(self.dataset)} món.", font=("Segoe UI", 10), bg=self.palette['bg'], fg=self.palette['fg_muted'])
        self.subtitle_lbl.pack(fill='x', padx=18)

        # Main area with sidebar and content
        main = tk.Frame(self, bg=self.palette['bg'])
        main.pack(fill='both', expand=True, padx=18, pady=12)
        main.grid_columnconfigure(1, weight=1)
        main.grid_rowconfigure(0, weight=1)

        # Sidebar
        self.sidebar = tk.Frame(main, bg=self.palette['bg'])
        self.sidebar.grid(row=0, column=0, sticky='nsw', padx=(0,14))

        tk.Label(self.sidebar, text="🧺 Nguyên liệu", bg=self.palette['bg'], fg=self.palette['fg_label'], font=("Segoe UI", 11, 'bold')).pack(anchor='w', pady=(2,6))
        self.entry_var = tk.StringVar()
        self.entry = ttk.Entry(self.sidebar, textvariable=self.entry_var, font=("Segoe UI", 11), width=28)
        self.entry.pack(fill='x', ipady=6)
        self.entry.bind('<Return>', lambda e: self.on_suggest())

        filt = tk.Frame(self.sidebar, bg=self.palette['bg'])
        filt.pack(fill='x', pady=(12,8))
        tk.Label(filt, text="🌏 Vùng miền", bg=self.palette['bg'], fg=self.palette['fg_label']).pack(anchor='w')
        regions = ["Toàn quốc", "Miền Bắc", "Miền Trung", "Miền Nam"]
        self.region_cb = ttk.Combobox(filt, values=regions, state='readonly', style=self._combo_style_name)
        try:
            self.region_cb.set(self.region_filter.get())
        except Exception:
            self.region_cb.current(0)
        self.region_cb.bind('<<ComboboxSelected>>', lambda e: self.region_filter.set(self.region_cb.get()))
        self.region_cb.pack(fill='x', pady=(2,8))

        tk.Label(filt, text="🍽 Loại món", bg=self.palette['bg'], fg=self.palette['fg_label']).pack(anchor='w')
        types = self._unique_types()
        if self.type_filter.get() not in types:
            self.type_filter.set('Tất cả')
        self.type_cb = ttk.Combobox(filt, values=types, state='readonly', style=self._combo_style_name)
        self.type_cb.set(self.type_filter.get())
        self.type_cb.bind('<<ComboboxSelected>>', lambda e: self.type_filter.set(self.type_cb.get()))
        self.type_cb.pack(fill='x', pady=(2,8))

        suggest_btn = tk.Button(self.sidebar, text="⚡ Gợi ý", bd=0, padx=16, pady=10, bg=self.palette['btn_bg'], fg="white", command=self.on_suggest)
        suggest_btn.pack(fill='x', pady=(6,0))
        self._add_hover_effect(suggest_btn, zoom=1.08)

        # Content area
        content = tk.Frame(main, bg=self.palette['bg'])
        content.grid(row=0, column=1, sticky='nsew')
        content.grid_rowconfigure(1, weight=1)
        content.grid_columnconfigure(0, weight=1)

        # results header
        self.results_header = tk.Label(content, text="Kết quả", font=("Segoe UI", 11, 'bold'), bg=self.palette['bg'], fg=self.palette['fg_title'])
        self.results_header.grid(row=0, column=0, sticky='w', pady=(0,8))

        # Results area
        self.results_canvas = tk.Canvas(content, bg=self.palette['bg'], highlightthickness=0)
        self.results_canvas.grid(row=1, column=0, sticky='nsew')

        self.scrollbar = ttk.Scrollbar(content, orient="vertical", command=self.results_canvas.yview)
        self.scrollbar.grid(row=1, column=1, sticky='ns')
        self.results_canvas.configure(yscrollcommand=self.scrollbar.set)

        self.results_container = tk.Frame(self.results_canvas, bg=self.palette['bg'])
        self.results_canvas.create_window((0,0), window=self.results_container, anchor='nw')

        self.results_container.bind("<Configure>", lambda e: self.results_canvas.configure(scrollregion=self.results_canvas.bbox("all")))
        self.results_canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        self.footer_lbl = tk.Label(self, text="Thuật toán: matching nguyên liệu (offline)", bg=self.palette['bg'], fg=self.palette['footer_fg'])
        self.footer_lbl.pack(side='bottom', pady=(0,8))

    # dataset chooser removed

    def _on_mousewheel(self, event):
        self.results_canvas.yview_scroll(int(-1*(event.delta/120)), "units")

    # Removed add/chips UI: suggestions are generated from the entry text when user clicks 'Gợi ý'

    def on_suggest(self):
        # Build provided_norm from entry text and then compute
        txt = self.entry_var.get().strip()
        parts = [p.strip() for p in txt.split(",") if p.strip()]
        if not parts:
            messagebox.showinfo("Thông báo", "Vui lòng nhập ít nhất một nguyên liệu vào ô tìm kiếm.")
            return
        self.provided = parts
        self.provided_norm = [normalize_text(p) for p in parts]
        thread = threading.Thread(target=self._compute_and_display)
        thread.daemon = True
        thread.start()

    def _compute_and_display(self):
        if not self.provided_norm:
            messagebox.showinfo("Thông báo", "Vui lòng thêm ít nhất một nguyên liệu.")
            return
        region = self.region_filter.get()
        dtype = self.type_filter.get()
        results = []
        for recipe in self.dataset:
            if region and region != "Toàn quốc":
                if recipe.get("mien_vung", "").strip() != region:
                    continue
            if dtype and dtype != "Tất cả":
                rtype = recipe.get("loai_mon", "")
                if normalize_text(rtype) != normalize_text(dtype):
                    continue
            matched_count, total, score, ingr_norm = match_score(recipe, self.provided_norm)
            if matched_count > 0:
                results.append({
                    "ten_mon": recipe.get("ten_mon", "Không tên"),
                    "matched": matched_count,
                    "total": total,
                    "score": score,
                    "nguyen_lieu_norm": ingr_norm,
                    "nguyen_lieu_raw": recipe.get("nguyen_lieu", []),
                    "mien_vung": recipe.get("mien_vung", ""),
                    "buoc_lam": recipe.get("buoc_lam", []),
                    "loai_mon": recipe.get("loai_mon", ""),
                    "time_minutes": recipe.get("time_minutes"),
                    "meta": recipe.get("meta", {})
                })
        results.sort(key=lambda x: (x['score'], x['matched']), reverse=True)
        results = results[:TOP_N]
        self._animate_show_results(results)

    def _animate_show_results(self, results):
        for w in self.results_container.winfo_children():
            w.destroy()
        self.last_results = results
        header = tk.Label(self.results_container, text=f"Kết quả: {len(results)} món phù hợp", font=("Segoe UI", 12, "bold"), bg=self.palette['bg'], fg=self.palette['fg_title'])
        header.pack(anchor='w', pady=(6,6))
        for idx, r in enumerate(results):
            delay = idx * 50
            self.after(delay, lambda rr=r: self._create_result_card(rr))

    def _create_result_card(self, r):
        card_w = 820
        card_h = 86
        radius = 12
        # create glassmorphism or solid depending on theme
        if self.theme_mode.get() == 'Dark':
            bg_img = glass_card_image(card_w, card_h, radius, shadow=True)
        else:
            bg_img = rounded_rect_image(card_w, card_h, radius, fill=(255,255,255,255), shadow=True)
        tk_img = ImageTk.PhotoImage(bg_img)

        # Use a canvas so we can draw the background image and text without
        # placing rectangular child widgets that obscure the rounded corners.
        canvas_w, canvas_h = bg_img.size
        container = tk.Canvas(self.results_container, width=canvas_w, height=canvas_h, bg=self.palette['bg'], highlightthickness=0)
        container.pack(anchor='w', pady=10)
        container.bg_image = tk_img  # keep reference
        container.create_image(0, 0, anchor='nw', image=tk_img)

        # positions are relative to the top-left of the white rounded rect which
        # lives at (0,0) inside the bg image
        text_x = 18
        text_y = 10
        # accent by type
        loai_raw = r.get('loai_mon', '') if isinstance(r, dict) else ''
        type_group = map_loai_mon_to_group(loai_raw)
        accent = accent_color_for_type(type_group)
        # left accent strip
        container.create_rectangle(8, 8, 12, canvas_h-8, fill=accent, width=0)

        title_item = container.create_text(text_x, text_y, anchor='nw', text=r['ten_mon'], font=("Segoe UI", 11, "bold"), fill=self.palette['card_title'])
        # compose meta line with score and time
        time_txt = f" · ~{r.get('time_minutes')} phút" if r.get('time_minutes') else ""
        score_item = container.create_text(text_x, 36, anchor='nw', text=f"Độ phù hợp: {r['score']:.2f}  ({r['matched']}/{r['total']}){time_txt}", fill=self.palette['card_meta1'])
        region_item = container.create_text(320, 36, anchor='nw', text=f"Vùng: {r.get('mien_vung','')}", fill=self.palette['card_meta2'])

        matched_names = []
        for i_idx, ing in enumerate(r['nguyen_lieu_norm']):
            for p in self.provided_norm:
                if p and (p in ing or ing in p):
                    matched_names.append(r['nguyen_lieu_raw'][i_idx] if i_idx < len(r['nguyen_lieu_raw']) else ing)
                    break
        matched_txt = ", ".join(matched_names[:6])
        if len(matched_names) > 6:
            matched_txt += ", ..."
        mg_item = container.create_text(text_x, 56, anchor='nw', text=f"Nguyên liệu trùng: {matched_txt}", fill=self.palette['match_fg'])

        # type pill badge
        pill_bg = '#eef2ff' if self.theme_mode.get() == 'Light' else '#e2e8f0'
        pill_fg = accent
        pill_text = loai_raw or type_group
        pill = tk.Label(container, text=pill_text, bg=pill_bg, fg=pill_fg, font=("Segoe UI", 9, 'bold'))
        pill.configure(padx=10, pady=1)
        container.create_window(canvas_w-20, 14, window=pill, anchor='ne')

        # hover: change relief-like look by adding a subtle rectangle highlight
        def on_enter(event, c=container):
            if not c.find_withtag('hover'):
                c.create_rectangle(6, 6, canvas_w-6, canvas_h-6, outline=self.palette['hover_outline'], width=2, tags=('hover',), fill='')
                # emphasize accent on hover by drawing a thicker strip overlay
                c.create_rectangle(6, 8, 14, canvas_h-8, outline='', fill=accent, tags=('hover',))
                # micro-anim: lift up slightly
                c.move('all', 0, -1)

        def on_leave(event, c=container):
            # only remove hover if pointer actually left the widget
            x_root = event.x_root
            y_root = event.y_root
            x1 = c.winfo_rootx()
            y1 = c.winfo_rooty()
            x2 = x1 + c.winfo_width()
            y2 = y1 + c.winfo_height()
            if x1 <= x_root <= x2 and y1 <= y_root <= y2:
                return
            c.delete('hover')
            c.move('all', 0, 1)

        container.tag_bind('all', '<Enter>', on_enter)
        container.tag_bind('all', '<Leave>', on_leave)

        # click to open detail view
        container.bind('<Button-1>', lambda e, rr=r: self._open_detail(rr))

    def _card_hover_zoom(self, container, inner, zoom_in=True):
        # With the canvas-based card we simply toggle a lightweight visual
        # effect handled by the canvas hover handlers; this function kept for
        # compatibility with older code paths.
        return

    def _open_detail(self, r):
        """Open a polished Toplevel with a rounded shadowed card and themed content."""
        win = tk.Toplevel(self)
        win.title(r.get('ten_mon', 'Chi tiết món'))
        win.geometry('720x540')
        win.configure(bg=self.palette['bg'])
        try:
            win.attributes('-alpha', 0.0)
        except Exception:
            pass

        # Outer container
        host = tk.Frame(win, bg=self.palette['bg'])
        host.pack(fill='both', expand=True, padx=16, pady=16)

        # Card background with shadow
        card_w, card_h = 660, 480
        card_img = glass_card_image(card_w, card_h, 16, shadow=True) if self.theme_mode.get() == 'Dark' else rounded_rect_image(card_w, card_h, 16, fill=(255,255,255,255), shadow=True)
        card_tk = ImageTk.PhotoImage(card_img)

        card_canvas = tk.Canvas(host, width=card_w+12, height=card_h+12, bg=self.palette['bg'], highlightthickness=0)
        card_canvas.pack(fill='both', expand=False)
        card_canvas.bg = card_tk
        card_canvas.create_image(0, 0, anchor='nw', image=card_tk)

        # Scrollable content inside card
        inner = tk.Frame(card_canvas, bg='#ffffff')
        card_canvas.create_window((12,12), window=inner, anchor='nw')

        # Title and meta
        title = tk.Label(inner, text=r.get('ten_mon', ''), font=("Segoe UI", 16, 'bold'), fg='#0f172a', bg='#ffffff')
        title.pack(anchor='w', padx=16, pady=(16,4))
        # build meta info line
        m = r.get('meta', {}) or {}
        parts = [
            f"Vùng: {r.get('mien_vung','')}",
            f"Độ phù hợp: {r.get('score',0):.2f}"
        ]
        if r.get('time_minutes'):
            parts.append(f"Thời gian ~{r.get('time_minutes')} phút")
        if m.get('method'):
            parts.append(f"Phương pháp: {m.get('method')}")
        # temp details
        for k in ("simmer_temp_c","pan_temp_c","oil_temp_c","oven_temp_c"):
            if m.get(k):
                parts.append(f"{k.replace('_',' ').title()}: {m.get(k)}°C")
        meta_lbl = tk.Label(inner, text="  ·  ".join(parts), fg='#64748b', bg='#ffffff', wraplength=620, justify='left')
        meta_lbl.pack(anchor='w', padx=16)

        # Divider
        sep1 = tk.Frame(inner, height=1, bg='#e5e7eb')
        sep1.pack(fill='x', padx=16, pady=(12,8))

        # Ingredients section
        ing_header = tk.Label(inner, text='Nguyên liệu', font=("Segoe UI", 12, 'bold'), fg='#0f172a', bg='#ffffff')
        ing_header.pack(anchor='w', padx=16)
        ing_wrap = tk.Frame(inner, bg='#ffffff')
        ing_wrap.pack(fill='x', padx=12, pady=(6,2))
        for ing in r.get('nguyen_lieu_raw', []):
            row = tk.Frame(ing_wrap, bg='#ffffff')
            row.pack(anchor='w', fill='x')
            tk.Label(row, text='•', fg='#0f172a', bg='#ffffff').pack(side='left', padx=(4,6))
            tk.Label(row, text=ing, fg='#0f172a', bg='#ffffff', justify='left', anchor='w', wraplength=600).pack(side='left', fill='x')

        # Divider
        sep2 = tk.Frame(inner, height=1, bg='#e5e7eb')
        sep2.pack(fill='x', padx=16, pady=(10,8))

        # Steps section
        steps = r.get('buoc_lam', [])
        if steps:
            step_header = tk.Label(inner, text='Cách làm', font=("Segoe UI", 12, 'bold'), fg='#0f172a', bg='#ffffff')
            step_header.pack(anchor='w', padx=16)
            steps_wrap = tk.Frame(inner, bg='#ffffff')
            steps_wrap.pack(fill='x', padx=12, pady=(6,2))
            for i, s in enumerate(steps, start=1):
                tk.Label(steps_wrap, text=f"{i}.", fg='#0f172a', bg='#ffffff', width=3, anchor='n').pack(side='left')
                tk.Label(steps_wrap, text=s, fg='#0f172a', bg='#ffffff', justify='left', anchor='w', wraplength=600).pack(side='left', fill='x')

        # Enable vertical scrolling if content exceeds card height
        def _update_scrollregion(_evt=None):
            bbox = card_canvas.bbox('all')
            card_canvas.configure(scrollregion=bbox)
        inner.bind('<Configure>', _update_scrollregion)
        vbar = ttk.Scrollbar(host, orient='vertical', command=card_canvas.yview)
        card_canvas.configure(yscrollcommand=vbar.set)
        vbar.place(in_=card_canvas, relx=1.0, x=-2, y=14, height=card_h-8, anchor='ne')

        # Fade-in for the detail window
        def _fade(alpha=0.0):
            try:
                win.attributes('-alpha', alpha)
            except Exception:
                return
            if alpha >= 1.0:
                return
            win.after(16, lambda: _fade(alpha+0.08))
        _fade(0.0)

    def _add_hover_effect(self, widget, zoom=1.06):
        def enter(e):
            widget.configure(relief='raised')
            try:
                widget.configure(font=("Segoe UI", 10, "bold"))
                if isinstance(widget, tk.Button):
                    widget.configure(bg=self.palette['btn_bg_hover'])
            except Exception:
                pass
        def leave(e):
            widget.configure(relief='flat')
            try:
                widget.configure(font=("Segoe UI", 10))
                if isinstance(widget, tk.Button):
                    widget.configure(bg=self.palette['btn_bg'])
            except Exception:
                pass
        widget.bind("<Enter>", enter)
        widget.bind("<Leave>", leave)

    def _on_theme_toggle(self):
        self.theme_mode.set('Dark' if self.dark_var.get() else 'Light')
        self.palette = self._palette(self.theme_mode.get())
        # re-setup ttk styles for new palette
        self.setup_styles()
        # apply backgrounds
        self.configure(bg=self.palette['bg'])
        self.top_frame.configure(bg=self.palette['bg'])
        self.results_canvas.configure(bg=self.palette['bg'])
        self.results_container.configure(bg=self.palette['bg'])
        # labels
        self.title_lbl.configure(bg=self.palette['bg'], fg=self.palette['fg_title'])
        self.subtitle_lbl.configure(bg=self.palette['bg'], fg=self.palette['fg_muted'])
        self.footer_lbl.configure(bg=self.palette['bg'], fg=self.palette['footer_fg'])
        # inputs
        try:
            self.region_cb.configure(style=self._combo_style_name)
            self.type_cb.configure(style=self._combo_style_name)
        except Exception:
            pass
        # re-render results with new palette
        self._animate_show_results(self.last_results)
        # persist
        try:
            with PREF_PATH.open('w', encoding='utf-8') as pf:
                json.dump({'theme': self.theme_mode.get()}, pf)
        except Exception:
            pass

    def _fade_in(self, alpha):
        alpha += 0.06
        if alpha >= 1.0:
            self.attributes("-alpha", 1.0)
        else:
            self.attributes("-alpha", alpha)
            self.after(16, self._fade_in, alpha)

def main():
    data, path = load_dataset(DATA_PATHS)
    if data is None:
        # start with empty dataset but allow user to choose
        data = []
        path = "(not found)"
    app = RecipeRecommenderApp(data, path)
    app.mainloop()

if __name__ == '__main__':
    main()
