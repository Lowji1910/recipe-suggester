Recipe Suggester (Tkinter GUI)

This is an offline, local Tkinter application that suggests Vietnamese recipes using only the provided JSON dataset `vietnam_recipes_1000.json`.
The app does NOT call any web services or external APIs. It works purely from the local dataset you uploaded.

Requirements
- Python 3.8+
- Pillow (PIL)

Install dependencies (PowerShell) - offline-only set:

    python -m pip install --upgrade pip
    pip install -r requirements-offline.txt

Run (PowerShell):

    python recipe_gui_tk.py

- The app will try to find the dataset in a few default locations (project root `./`, `./data/`, and `d:\\Downloads`). Use the "Chọn dataset khác" button to load the JSON manually if it's stored elsewhere.
- The UI uses rounded cards, hover effects and simple animations. For better visuals you can install `customtkinter` and update the code to use it.
Notes
- The app will try to find the dataset in a few default locations (project root `./`, `./data/`, and `d:\\Downloads`). If not found, it will NOT attempt to download anything — move `vietnam_recipes_1000.json` to `recipe-suggester/data/` and restart.
 - The UI uses rounded cards, hover effects and simple animations. No network access is required or used by the app. Online translation features were removed; use the offline helpers in `utils/vietnamize.py`.
- The app will try to find the dataset in a few default locations (project root `./`, `./data/`, and `d:\\Downloads`). Use the "Chọn dataset khác" button to load the JSON manually if it's stored elsewhere.
- The UI uses rounded cards, hover effects and simple animations. For better visuals you can install `customtkinter` and update the code to use it.
# Recipe Suggester - Gợi ý món ăn dựa trên nguyên liệu có sẵn

## Yêu cầu
- Python 3.13
- Thư viện: customtkinter, pillow, pandas, scikit-learn

Cài đặt:
```
python -m pip install -r requirements.txt
```

Chạy:
```
python -m pip install -r requirements.txt
```

Mô tả: Ứng dụng demo baseline matching: nhập danh sách nguyên liệu (ngăn cách bằng `;` ) -> gợi ý món phù hợp.
