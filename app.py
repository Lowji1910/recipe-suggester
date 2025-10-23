# app.py
import os
import threading
import time
from pathlib import Path
import customtkinter as ctk
from PIL import Image, ImageTk, ImageDraw
from utils.data_loader import load_recipes
from models.matcher import rank_recipes

# --- Config theme ---
ctk.set_appearance_mode("System")  # Light / Dark / System
ctk.set_default_color_theme("blue")  # built-in themes

# --- Helpers to create rounded images / placeholder ---
ASSETS_DIR = Path(__file__).parent / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
PLACEHOLDER_PATH = ASSETS_DIR / "placeholder.png"

def ensure_placeholder():
    if not PLACEHOLDER_PATH.exists():
        # tạo 1 ảnh placeholder đơn giản
        img = Image.new("RGBA", (400, 300), (240,240,240,255))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([(10,10),(390,290)], 20, fill=(220,220,220,255))
        draw.text((130,140), "No Image", fill=(100,100,100))
        img.save(str(PLACEHOLDER_PATH))

def rounded_image(pil_img, size=(180,120), radius=18):
    pil_img = pil_img.convert("RGBA")
    pil_img = pil_img.resize(size, Image.LANCZOS)
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([0,0,size[0],size[1]], radius, fill=255)
    out = Image.new("RGBA", size, (0,0,0,0))
    out.paste(pil_img, (0,0), mask=mask)
    return out

# --- GUI App ---
class RecipeSuggesterApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Gợi ý món ăn từ nguyên liệu có sẵn")
        self.geometry("1000x650")
        self.minsize(900,600)

        # fade-in animation (smoother)
        self.attributes("-alpha", 0.0)
        self.after(10, self._fade_in, 0.0)

        # load data
        ensure_placeholder()
        self.recipes_df = load_recipes()

        # layout: left input panel, right results panel
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # LEFT PANEL - input
        self.left_frame = ctk.CTkFrame(master=self, corner_radius=18)
        self.left_frame.grid(row=0, column=0, padx=20, pady=20, sticky="ns")
        self.left_frame.grid_rowconfigure(4, weight=1)

        # Title
        self.title_label = ctk.CTkLabel(self.left_frame, text="Nhập nguyên liệu của bạn", font=ctk.CTkFont(size=20, weight="bold"))
        self.title_label.grid(row=0, column=0, padx=20, pady=(20,8))

        # Instructions
        self.info_label = ctk.CTkLabel(self.left_frame, text="Nhập bằng dấu ; (ví dụ: trứng; cà chua; hành lá)", wraplength=240, justify="left")
        self.info_label.grid(row=1, column=0, padx=20)

        # Input box (multiline)
        self.input_box = ctk.CTkTextbox(self.left_frame, width=300, height=120, corner_radius=12)
        self.input_box.grid(row=2, column=0, padx=20, pady=10)

        # Buttons - Search + Clear
        btn_frame = ctk.CTkFrame(self.left_frame, fg_color="transparent")
        btn_frame.grid(row=3, column=0, pady=10, padx=20, sticky="ew")
        btn_frame.grid_columnconfigure((0,1), weight=1)

        self.search_btn = ctk.CTkButton(btn_frame, text="Gợi ý món", command=self.on_search, corner_radius=12, height=40)
        self.search_btn.grid(row=0, column=0, padx=(0,8), sticky="ew")
        self.clear_btn = ctk.CTkButton(btn_frame, text="Xóa", command=self.on_clear, corner_radius=12, height=40, fg_color="#f0f0f0", text_color="#222")
        self.clear_btn.grid(row=0, column=1, padx=(8,0), sticky="ew")

        # Quick tags (common ingredients) with hover effect
        tags_label = ctk.CTkLabel(self.left_frame, text="Nguyên liệu nhanh:", font=ctk.CTkFont(size=13, weight="bold"))
        tags_label.grid(row=4, column=0, padx=20, sticky="nw", pady=(6,4))
        self._render_quick_tags()

        # RIGHT PANEL - results
        self.right_frame = ctk.CTkFrame(master=self, corner_radius=18)
        self.right_frame.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")
        self.right_frame.grid_rowconfigure(1, weight=1)
        self.right_frame.grid_columnconfigure(0, weight=1)

        # search summary & sort
        self.summary_label = ctk.CTkLabel(self.right_frame, text="Chưa có tìm kiếm", font=ctk.CTkFont(size=16, weight="bold"))
        self.summary_label.grid(row=0, column=0, sticky="w", padx=20, pady=(18,10))

        # results canvas (scrollable)
        self.results_canvas = ctk.CTkScrollableFrame(self.right_frame, corner_radius=12)
        self.results_canvas.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")

        # status bar
        self.status = ctk.CTkLabel(self.right_frame, text="", height=24)
        self.status.grid(row=2, column=0, padx=20, pady=(8,18), sticky="w")

        # initial
        self.search_results = []
        self._load_placeholder_image()

    def _fade_in(self, alpha):
        alpha += 0.06
        if alpha >= 1.0:
            self.attributes("-alpha", 1.0)
        else:
            self.attributes("-alpha", alpha)
            self.after(16, self._fade_in, alpha)

    def _load_placeholder_image(self):
        img = Image.open(str(PLACEHOLDER_PATH))
        img = rounded_image(img, size=(360,240), radius=20)
        self.placeholder_tk = ImageTk.PhotoImage(img)

    def _render_quick_tags(self):
        common = ["trứng","cà chua","hành lá","cơm","bánh mì","ức gà","mì","bơ"]
        frame = ctk.CTkFrame(self.left_frame, fg_color="transparent")
        frame.grid(row=5, column=0, sticky="w", padx=20, pady=(4,20))
        for i, t in enumerate(common):
            btn = ctk.CTkButton(frame, text=t, width=100, height=30, corner_radius=12, fg_color="#e6f0ff", text_color="#003366")
            btn.grid(row=i//2, column=i%2, padx=6, pady=6)
            # hover effect: change bg on enter/leave
            def on_enter(e, b=btn):
                b.configure(fg_color="#cde0ff")
            def on_leave(e, b=btn):
                b.configure(fg_color="#e6f0ff")
            btn.bind("<Enter>", on_enter)
            btn.bind("<Leave>", on_leave)
            # click to append to input
            btn.configure(command=lambda tt=t: self._append_ingredient(tt))

    def _append_ingredient(self, text):
        cur = self.input_box.get("0.0", "end").strip()
        if cur and not cur.endswith(';'):
            cur = cur + '; '
        new = cur + text + '; '
        self.input_box.delete("0.0", "end")
        self.input_box.insert("0.0", new)

    def on_clear(self):
        # button press animation (shrink & restore)
        def anim(btn):
            orig = btn.cget("height")
            btn.configure(height=28)
            self.after(120, lambda: btn.configure(height=orig))
        anim(self.clear_btn)
        self.input_box.delete("0.0", "end")
        self.results_canvas.destroy()
        self.results_canvas = ctk.CTkScrollableFrame(self.right_frame, corner_radius=12)
        self.results_canvas.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        self.summary_label.configure(text="Đã xóa - nhập nguyên liệu mới")

    def on_search(self):
        # click animation
        self.search_btn.configure(state="disabled")
        self.search_btn.after(120, lambda: self.search_btn.configure(state="normal"))

        raw = self.input_box.get("0.0", "end").strip()
        user_ings = [i.strip().lower() for i in raw.split(';') if i.strip()]
        if not user_ings:
            self.summary_label.configure(text="Vui lòng nhập ít nhất 1 nguyên liệu.")
            return
        # update summary
        self.summary_label.configure(text=f"Đang tìm món phù hợp với: {', '.join(user_ings)}")
        # run matching in background thread to keep UI responsive
        threading.Thread(target=self._search_and_render, args=(user_ings,), daemon=True).start()

    def _search_and_render(self, user_ings):
        # small delay to allow UI click animation
        time.sleep(0.08)
        results = rank_recipes(user_ings, self.recipes_df, topk=20)
        self.search_results = results
        # update GUI on main thread
        self.after(0, lambda: self._display_results(results, user_ings))

    def _display_results(self, results, user_ings):
        # clear existing results frame
        self.results_canvas.destroy()
        self.results_canvas = ctk.CTkScrollableFrame(self.right_frame, corner_radius=12)
        self.results_canvas.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")

        if not results:
            ctk.CTkLabel(self.results_canvas, text="Không tìm thấy món phù hợp.").pack(padx=20, pady=20)
            return

        for idx, r in enumerate(results):
            # each recipe card
            card = ctk.CTkFrame(self.results_canvas, corner_radius=14, height=120)
            card.pack(fill="x", padx=12, pady=10)
            card.grid_columnconfigure(1, weight=1)

            # image (placeholder for now)
            img_lbl = ctk.CTkLabel(card, image=self.placeholder_tk, text="")
            img_lbl.grid(row=0, column=0, rowspan=2, padx=10, pady=10)

            # title and meta
            title = ctk.CTkLabel(card, text=f"{r['name']}", font=ctk.CTkFont(size=15, weight="bold"))
            title.grid(row=0, column=1, sticky="w", padx=6, pady=(12,0))
            meta = ctk.CTkLabel(card, text=f"Score: {r['score']} · Thiếu: {len(r['missing'])} · {r.get('time_minutes','?')} phút", text_color="#666")
            meta.grid(row=1, column=1, sticky="w", padx=6)

            # actions: show details button
            show_btn = ctk.CTkButton(card, text="Xem chi tiết", width=120, corner_radius=12,
                                     command=lambda rr=r: self._open_detail_modal(rr))
            show_btn.grid(row=0, column=2, rowspan=2, padx=12, pady=12)

            # hover highlight on card
            def on_enter(e, c=card):
                c.configure(fg_color="#f5faff")
            def on_leave(e, c=card):
                c.configure(fg_color="transparent")
            card.bind("<Enter>", on_enter)
            card.bind("<Leave>", on_leave)

        self.summary_label.configure(text=f"Tìm thấy {len(results)} món. Hiển thị theo mức phù hợp.")

    def _open_detail_modal(self, recipe):
        modal = ctk.CTkToplevel(self)
        modal.geometry("640x420")
        modal.title(recipe['name'])
        modal.transient(self)
        modal.grab_set()

        # animated slide-in: start off-screen then move
        x = self.winfo_x() + 60
        y = self.winfo_y() + 60
        modal.geometry(f"+{x}+{y+40}")
        self._animate_slide_in(modal, target_y=y)

        # content
        left = ctk.CTkFrame(modal, corner_radius=12)
        left.place(relx=0.02, rely=0.04, relwidth=0.45, relheight=0.9)
        right = ctk.CTkFrame(modal, corner_radius=12)
        right.place(relx=0.5, rely=0.04, relwidth=0.48, relheight=0.9)

        # image
        img_lbl = ctk.CTkLabel(left, image=self.placeholder_tk, text="")
        img_lbl.pack(padx=10, pady=10)

        # recipe meta
        ctk.CTkLabel(right, text=recipe['name'], font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="w", padx=12, pady=(10,6))
        ctk.CTkLabel(right, text=f"Thời gian: {recipe.get('time_minutes','?')} phút · Loại: {recipe.get('cuisine','')}", text_color="#666").pack(anchor="w", padx=12)

        # matched / missing
        matched = ", ".join(recipe['matched']) if recipe['matched'] else "Không có"
        missing = ", ".join(recipe['missing']) if recipe['missing'] else "Đủ nguyên liệu"
        ctk.CTkLabel(right, text=f"Nguyên liệu có: {matched}", wraplength=300, anchor="w").pack(anchor="w", padx=12, pady=(12,6))
        ctk.CTkLabel(right, text=f"Nguyên liệu thiếu: {missing}", wraplength=300, anchor="w", text_color="#b33").pack(anchor="w", padx=12)

        # steps (from dataframe if exists)
        recipe_row = self.recipes_df[self.recipes_df['id'] == recipe['id']]
        steps_text = recipe_row['steps'].iloc[0] if not recipe_row.empty else "Không có hướng dẫn chi tiết."
        txt = ctk.CTkTextbox(right, width=300, height=160, corner_radius=8)
        txt.pack(padx=12, pady=12)
        txt.insert("0.0", steps_text)
        txt.configure(state="disabled")

        # close button
        ctk.CTkButton(modal, text="Đóng", command=modal.destroy).place(relx=0.82, rely=0.92, anchor="center")

    def _animate_slide_in(self, win, target_y, steps=8):
        # slide-up animation
        geom = win.geometry()
        # parse +X+Y
        if '+' in geom:
            parts = geom.split('+')
            try:
                cur_x = int(parts[1])
                cur_y = int(parts[2])
            except:
                cur_x, cur_y = win.winfo_x(), win.winfo_y()
        else:
            cur_x, cur_y = win.winfo_x(), win.winfo_y()
        dy = (target_y - cur_y) / steps
        def step(i=0):
            nonlocal cur_y
            if i >= steps:
                win.geometry(f"+{cur_x}+{int(target_y)}")
                return
            cur_y += dy
            win.geometry(f"+{cur_x}+{int(cur_y)}")
            win.after(16, lambda: step(i+1))
        step()

if __name__ == "__main__":
    app = RecipeSuggesterApp()
    app.mainloop()