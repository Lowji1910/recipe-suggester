import customtkinter as ctk
from utils.data_loader import load_recipes
from models.matcher import rank_recipes

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")


class RecipeApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("🍳 Gợi Ý Món Ăn")
        self.geometry("800x600")
        # unified DataFrame
        self.recipes_df = load_recipes()

        self.create_widgets()

    def create_widgets(self):
        self.title_label = ctk.CTkLabel(
            self, text="Gợi Ý Món Ăn Dựa Trên Nguyên Liệu Có Sẵn",
            font=ctk.CTkFont(size=22, weight="bold")
        )
        self.title_label.pack(pady=20)

        self.input_box = ctk.CTkEntry(
            self, placeholder_text="Nhập nguyên liệu, cách nhau bởi dấu phẩy...",
            width=500, height=40, corner_radius=20
        )
        self.input_box.pack(pady=10)

        self.suggest_button = ctk.CTkButton(
            self, text="Gợi ý món ăn 🍽", corner_radius=20,
            command=self.on_suggest_click
        )
        self.suggest_button.pack(pady=15)

        # Vietnamize and save dataset button
        self.vn_button = ctk.CTkButton(
            self, text="Việt hóa & lưu CSV", corner_radius=16,
            command=self.on_vietnamize_click
        )
        self.vn_button.pack(pady=6)

        self.result_frame = ctk.CTkScrollableFrame(
            self, width=700, height=350, corner_radius=15
        )
        self.result_frame.pack(pady=10)

    def on_suggest_click(self):
        for widget in self.result_frame.winfo_children():
            widget.destroy()

        user_input = self.input_box.get()
        ingredients = [i.strip().lower() for i in user_input.split(',') if i.strip()]
        recommendations = rank_recipes(ingredients, self.recipes_df, topk=10)

        if not recommendations:
            ctk.CTkLabel(self.result_frame, text="❌ Không tìm thấy món phù hợp.").pack()
            return

        for r in recommendations:
            frame = ctk.CTkFrame(self.result_frame, corner_radius=15)
            frame.pack(pady=5, fill="x")

            name_label = ctk.CTkLabel(frame, text=r['name'], font=ctk.CTkFont(size=16, weight="bold"))
            name_label.pack(anchor="w", padx=10, pady=5)

            steps_preview = (self.recipes_df[self.recipes_df['id'] == r['id']]['steps'].iloc[0]
                             if not self.recipes_df.empty else '')
            steps_preview = steps_preview.split('\n')[0] if steps_preview else ''
            meta = f"Score: {r['score']} · Thiếu: {len(r['missing'])}"
            ctk.CTkLabel(frame, text=meta, text_color="#666").pack(anchor="w", padx=10)
            if steps_preview:
                ctk.CTkLabel(frame, text=steps_preview, wraplength=650, justify="left").pack(anchor="w", padx=10, pady=5)

    def on_vietnamize_click(self):
        # Create a vietnamized CSV under data/
        try:
            df_vi = load_recipes(vietnamize=True, method="deep", provider="google", save_vietnamized_to="data/recipes_vi.csv")
            msg = f"✅ Đã việt hóa {len(df_vi)} món và lưu: data/recipes_vi.csv"
        except Exception as e:
            msg = f"❌ Lỗi việt hóa: {e}"
        ctk.CTkLabel(self, text=msg).pack()
