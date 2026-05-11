# -*- coding: utf-8 -*-
"""
Escandallo Simple (Windows / local) — UI v2
---------------------------------------------
Mejora visual sobre Tkinter/ttk manteniendo toda la logica y BD original.

Tema: "vista" > "xpnative" > "clam".  Tipografia: Segoe UI (fallback: default).
Estilos ttk: Header.TLabel, Subheader.TLabel, Card.TLabelframe, Accent.TButton.
Layout responsivo con grid + columnconfigure/rowconfigure.
Treeviews con filas alternas (striped) y scrollbars.
Barra de estado inferior para notificaciones transitorias.
Sin dependencias externas: solo stdlib de Python.
"""
from __future__ import annotations

import os
import sqlite3
import sys
import csv
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Tuple, Dict, Any

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, font as tkfont


APP_NAME = "Escandallo Simple"
DB_FILENAME = "escandallo.sqlite"

# Colores para filas alternas en Treeview
_STRIPE_EVEN = "#ffffff"
_STRIPE_ODD = "#f2f6fa"


def iso_now() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def get_data_dir() -> str:
    """
    Carpeta portable donde se guardan los datos (db, exportaciones):
    - En desarrollo: junto a escandallo.py, en ./DATOS
    - En .exe: junto al ejecutable, en ./DATOS
    """
    if getattr(sys, "frozen", False):
        base = os.path.dirname(os.path.abspath(sys.executable))
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(base, "DATOS")
    os.makedirs(path, exist_ok=True)
    return path


def parse_float(text: str, field_name: str) -> float:
    """
    Acepta '12,34' o '12.34'. Lanza ValueError con mensaje amigable.
    """
    if text is None:
        raise ValueError(f"{field_name}: vacío")
    s = str(text).strip().replace(",", ".")
    if s == "":
        raise ValueError(f"{field_name}: vacío")
    try:
        return float(s)
    except ValueError:
        raise ValueError(f"{field_name}: '{text}' no es un número válido")


def normalize_search_text(text: str) -> str:
    """Normaliza texto para busquedas flexibles (sin acentos y sin distinguir mayusculas)."""
    if not text:
        return ""
    norm = unicodedata.normalize("NFD", str(text).casefold().strip())
    return "".join(ch for ch in norm if unicodedata.category(ch) != "Mn")


def fmt_money(x: float) -> str:
    return f"{x:.4f}".rstrip("0").rstrip(".") if abs(x) >= 0.0001 else f"{x:.6f}".rstrip("0").rstrip(".")


def fmt_excel_num(x: float) -> str:
    """
    Formato para CSV compatible con Excel ES: coma decimal.
    """
    return fmt_money(float(x)).replace(".", ",")


def fmt_euro(x: float) -> str:
    """Formato euro para display: 2 decimales si >= 0.01, mas precision si es menor."""
    if abs(x) >= 0.01:
        return f"{x:.2f} \u20ac"
    return f"{fmt_money(x)} \u20ac"


def create_cookie_icon(size: int = 32) -> tk.PhotoImage:
    """
    Icono de cookie "mordida" dibujado en memoria (sin archivos ni dependencias).
    """
    img = tk.PhotoImage(width=size, height=size)
    cx = size // 2
    cy = size // 2
    radius = max(4, size // 2 - 3)

    color_cookie = "#C68642"
    color_edge = "#A0642C"
    color_chip = "#5A3A22"

    # Mordida (circulo recortado en la esquina superior derecha)
    bite_cx = cx + max(2, radius // 2)
    bite_cy = cy - max(2, radius // 2)
    bite_r = max(2, size // 7)
    bite_r2 = bite_r * bite_r

    # Base de la galleta (circulo con borde sutil), dejando la mordida fuera.
    r2 = radius * radius
    inner_r = max(1, radius - 2)
    inner_r2 = inner_r * inner_r
    for y in range(size):
        for x in range(size):
            dx = x - cx
            dy = y - cy
            d2 = dx * dx + dy * dy
            bdx = x - bite_cx
            bdy = y - bite_cy
            bite_d2 = bdx * bdx + bdy * bdy
            if d2 <= r2 and bite_d2 > bite_r2:
                img.put(color_edge if d2 >= inner_r2 else color_cookie, (x, y))

    # Chips
    chip_centers = [
        (cx - 6, cy - 5),
        (cx + 4, cy - 6),
        (cx - 3, cy + 2),
        (cx + 6, cy + 4),
        (cx - 8, cy + 6),
    ]
    chip_r = max(1, size // 10)
    chip_r2 = chip_r * chip_r
    for ccx, ccy in chip_centers:
        for y in range(ccy - chip_r, ccy + chip_r + 1):
            if y < 0 or y >= size:
                continue
            for x in range(ccx - chip_r, ccx + chip_r + 1):
                if x < 0 or x >= size:
                    continue
                dx = x - ccx
                dy = y - ccy
                if dx * dx + dy * dy <= chip_r2:
                    img.put(color_chip, (x, y))

    # Migas de la mordida
    crumb_centers = [
        (bite_cx + bite_r - 1, bite_cy - 1),
        (bite_cx + bite_r + 2, bite_cy + 2),
        (bite_cx + bite_r - 2, bite_cy + 5),
    ]
    crumb_r = max(1, size // 14)
    crumb_r2 = crumb_r * crumb_r
    for ccx, ccy in crumb_centers:
        for y in range(ccy - crumb_r, ccy + crumb_r + 1):
            if y < 0 or y >= size:
                continue
            for x in range(ccx - crumb_r, ccx + crumb_r + 1):
                if x < 0 or x >= size:
                    continue
                dx = x - ccx
                dy = y - ccy
                if dx * dx + dy * dy <= crumb_r2:
                    img.put(color_edge, (x, y))

    return img


def safe_div(a: float, b: float) -> float:
    return a / b if b else 0.0


# ---------------------------------------------------------------------------
# Utilidades UI
# ---------------------------------------------------------------------------

def setup_styles(root: tk.Tk) -> ttk.Style:
    """Configura tema y estilos ttk para toda la app."""
    style = ttk.Style(root)

    available = style.theme_names()
    for theme in ("vista", "xpnative", "clam"):
        if theme in available:
            try:
                style.theme_use(theme)
            except Exception:
                continue
            break

    # Detectar Segoe UI
    base_family = "Segoe UI"
    try:
        families = tkfont.families(root)
        if base_family not in families:
            base_family = ""
    except Exception:
        base_family = ""

    bf = base_family
    base_font = (bf, 10) if bf else ("TkDefaultFont", 10)
    header_font = (bf, 14, "bold") if bf else ("TkDefaultFont", 14, "bold")
    subheader_font = (bf, 11, "bold") if bf else ("TkDefaultFont", 11, "bold")
    small_font = (bf, 9) if bf else ("TkDefaultFont", 9)
    bold_font = (bf, 10, "bold") if bf else ("TkDefaultFont", 10, "bold")
    heading_font = (bf, 9, "bold") if bf else ("TkDefaultFont", 9, "bold")

    style.configure(".", font=base_font)

    # Encabezados
    style.configure("Header.TLabel", font=header_font)
    style.configure("Subheader.TLabel", font=subheader_font)
    style.configure("Bold.TLabel", font=bold_font)
    style.configure("Hint.TLabel", font=small_font, foreground="#666666")

    # Tarjetas (LabelFrame)
    style.configure("Card.TLabelframe", padding=12)
    style.configure("Card.TLabelframe.Label", font=subheader_font)

    # Botones
    style.configure("Accent.TButton", font=bold_font)

    # Treeview
    style.configure("Treeview", font=base_font, rowheight=26)
    style.configure("Treeview.Heading", font=heading_font)

    # Notebook tabs
    style.configure("TNotebook.Tab", font=base_font, padding=(16, 6))

    # Barra de estado
    style.configure("Status.TLabel", font=small_font, foreground="#333333")
    style.configure("Status.TFrame", relief="sunken")

    return style


def setup_tree_tags(tree: ttk.Treeview) -> None:
    """Configura tags para filas alternas."""
    tree.tag_configure("evenrow", background=_STRIPE_EVEN)
    tree.tag_configure("oddrow", background=_STRIPE_ODD)


def apply_stripes(tree: ttk.Treeview) -> None:
    """Aplica colores alternos a las filas existentes."""
    for i, item in enumerate(tree.get_children()):
        tag = "evenrow" if i % 2 == 0 else "oddrow"
        tree.item(item, tags=(tag,))


class StatusBar(ttk.Frame):
    """Barra de estado inferior con auto-limpieza."""

    def __init__(self, master: tk.Widget):
        super().__init__(master, style="Status.TFrame")
        self._label = ttk.Label(self, text="Listo", style="Status.TLabel", anchor="w")
        self._label.pack(fill="x", padx=8, pady=3)
        self._after_id: Optional[str] = None

    def set(self, msg: str, duration: int = 5000) -> None:
        if self._after_id:
            self.after_cancel(self._after_id)
        self._label.configure(text=msg)
        self._after_id = self.after(duration, self._reset)

    def _reset(self) -> None:
        self._label.configure(text="Listo")
        self._after_id = None


# ---------------------------------------------------------------------------
# Base de datos (sin cambios respecto al original)
# ---------------------------------------------------------------------------

class DB:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self.init_db()

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass

    def init_db(self) -> None:
        cur = self.conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS ingredients(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                unit TEXT NOT NULL,
                pack_qty REAL NOT NULL,
                pack_price REAL NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS ingredient_price_history(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ingredient_id INTEGER NOT NULL,
                pack_qty REAL NOT NULL,
                pack_price REAL NOT NULL,
                changed_at TEXT NOT NULL,
                FOREIGN KEY(ingredient_id) REFERENCES ingredients(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS products(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                yield_units REAL NOT NULL,
                unit_weight REAL,
                notes TEXT,
                margin_pct REAL NOT NULL DEFAULT 0,
                fixed_cost_per_batch REAL NOT NULL DEFAULT 0,
                pvp_manual REAL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS product_ingredients(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                ingredient_id INTEGER NOT NULL,
                qty REAL NOT NULL,
                FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE,
                FOREIGN KEY(ingredient_id) REFERENCES ingredients(id) ON DELETE RESTRICT,
                UNIQUE(product_id, ingredient_id)
            );

            CREATE TABLE IF NOT EXISTS product_cost_history(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                total_cost REAL NOT NULL,
                cost_per_unit REAL NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS app_settings(
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        self.conn.commit()
        self._ensure_products_margin_column()
        self._ensure_products_fixed_cost_column()
        self._ensure_products_pvp_manual_column()

    def _ensure_products_margin_column(self) -> None:
        cols = self.conn.execute("PRAGMA table_info(products);").fetchall()
        col_names = {str(r["name"]) for r in cols}
        if "margin_pct" not in col_names:
            self.conn.execute(
                "ALTER TABLE products ADD COLUMN margin_pct REAL NOT NULL DEFAULT 0;"
            )
            self.conn.commit()

    def _ensure_products_fixed_cost_column(self) -> None:
        cols = self.conn.execute("PRAGMA table_info(products);").fetchall()
        col_names = {str(r["name"]) for r in cols}
        if "fixed_cost_per_batch" not in col_names:
            self.conn.execute(
                "ALTER TABLE products ADD COLUMN fixed_cost_per_batch REAL NOT NULL DEFAULT 0;"
            )
            self.conn.commit()

    def _ensure_products_pvp_manual_column(self) -> None:
        cols = self.conn.execute("PRAGMA table_info(products);").fetchall()
        col_names = {str(r["name"]) for r in cols}
        if "pvp_manual" not in col_names:
            self.conn.execute(
                "ALTER TABLE products ADD COLUMN pvp_manual REAL NULL;"
            )
            self.conn.commit()

    # ---------- Ingredientes ----------
    def list_ingredients(self) -> List[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM ingredients ORDER BY name COLLATE NOCASE;"
        ).fetchall()

    def get_ingredient(self, ingredient_id: int) -> Optional[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM ingredients WHERE id=?;", (ingredient_id,)
        ).fetchone()

    def get_ingredient_by_name(self, name: str) -> Optional[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM ingredients WHERE name = ? COLLATE NOCASE;",
            (name.strip(),),
        ).fetchone()

    def ingredient_history(self, ingredient_id: int, limit: int = 4) -> List[sqlite3.Row]:
        return self.conn.execute(
            """
            SELECT * FROM ingredient_price_history
            WHERE ingredient_id=?
            ORDER BY changed_at DESC, id DESC
            LIMIT ?;
            """,
            (ingredient_id, limit),
        ).fetchall()

    def get_previous_ingredient_price(self, ingredient_id: int) -> Optional[Tuple[float, float]]:
        rows = self.conn.execute(
            """
            SELECT pack_qty, pack_price
            FROM ingredient_price_history
            WHERE ingredient_id=?
            ORDER BY changed_at DESC, id DESC
            LIMIT 2;
            """,
            (ingredient_id,),
        ).fetchall()
        if len(rows) < 2:
            return None
        previous = rows[1]
        return float(previous["pack_qty"]), float(previous["pack_price"])

    def products_using_ingredient(self, ingredient_id: int) -> List[sqlite3.Row]:
        return self.conn.execute(
            """
            SELECT p.id AS product_id,
                   p.name AS product_name,
                   p.yield_units,
                   pi.qty AS qty_in_recipe
            FROM product_ingredients pi
            JOIN products p ON p.id = pi.product_id
            WHERE pi.ingredient_id=?
            ORDER BY p.name COLLATE NOCASE;
            """,
            (ingredient_id,),
        ).fetchall()

    def save_ingredient(
        self,
        ingredient_id: Optional[int],
        name: str,
        unit: str,
        pack_qty: float,
        pack_price: float,
    ) -> int:
        now = iso_now()
        name = name.strip()
        unit = unit.strip()
        if not name:
            raise ValueError("El nombre del ingrediente no puede estar vacío")
        if not unit:
            raise ValueError("La unidad no puede estar vacía (ej: g, ml, ud)")
        if pack_qty <= 0:
            raise ValueError("La cantidad del pack debe ser > 0")
        if pack_price < 0:
            raise ValueError("El precio del pack no puede ser negativo")

        cur = self.conn.cursor()

        if ingredient_id is None:
            cur.execute(
                """
                INSERT INTO ingredients(name, unit, pack_qty, pack_price, updated_at)
                VALUES(?,?,?,?,?);
                """,
                (name, unit, pack_qty, pack_price, now),
            )
            ingredient_id = int(cur.lastrowid)
            cur.execute(
                """
                INSERT INTO ingredient_price_history(ingredient_id, pack_qty, pack_price, changed_at)
                VALUES(?,?,?,?);
                """,
                (ingredient_id, pack_qty, pack_price, now),
            )
        else:
            row = self.get_ingredient(ingredient_id)
            if row is None:
                raise ValueError("Ingrediente no encontrado (quizá se borró)")

            changed = (float(row["pack_qty"]) != float(pack_qty)) or (float(row["pack_price"]) != float(pack_price))
            cur.execute(
                """
                UPDATE ingredients
                SET name=?, unit=?, pack_qty=?, pack_price=?, updated_at=?
                WHERE id=?;
                """,
                (name, unit, pack_qty, pack_price, now, ingredient_id),
            )
            if changed:
                cur.execute(
                    """
                    INSERT INTO ingredient_price_history(ingredient_id, pack_qty, pack_price, changed_at)
                    VALUES(?,?,?,?);
                    """,
                    (ingredient_id, pack_qty, pack_price, now),
                )

        self.conn.commit()
        self._trim_history("ingredient_price_history", "ingredient_id", ingredient_id, keep=4, order_col="changed_at")
        return ingredient_id

    def delete_ingredient(self, ingredient_id: int) -> None:
        try:
            self.conn.execute("DELETE FROM ingredients WHERE id=?;", (ingredient_id,))
            self.conn.commit()
        except sqlite3.IntegrityError:
            raise ValueError("No se puede borrar: este ingrediente está usado en algún producto.")

    # ---------- Productos ----------
    def list_products(self) -> List[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM products ORDER BY name COLLATE NOCASE;"
        ).fetchall()

    def get_product(self, product_id: int) -> Optional[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM products WHERE id=?;", (product_id,)
        ).fetchone()

    def set_product_margin_pct(self, product_id: int, margin_pct: float) -> None:
        if margin_pct < 0:
            raise ValueError("El margen % no puede ser negativo")
        if self.get_product(product_id) is None:
            raise ValueError("Producto no encontrado")
        self.conn.execute(
            """
            UPDATE products
            SET margin_pct=?, updated_at=?
            WHERE id=?;
            """,
            (margin_pct, iso_now(), product_id),
        )
        self.conn.commit()

    def set_product_pvp_manual(self, product_id: int, pvp_manual: Optional[float]) -> None:
        if pvp_manual is not None and pvp_manual <= 0:
            raise ValueError("El PVP real debe ser > 0")
        if self.get_product(product_id) is None:
            raise ValueError("Producto no encontrado")
        self.conn.execute(
            """
            UPDATE products
            SET pvp_manual=?, updated_at=?
            WHERE id=?;
            """,
            (pvp_manual, iso_now(), product_id),
        )
        self.conn.commit()

    def _get_setting_text(self, key: str) -> Optional[str]:
        row = self.conn.execute(
            "SELECT value FROM app_settings WHERE key=?;",
            (key,),
        ).fetchone()
        if row is None:
            return None
        return str(row["value"])

    def _set_setting_text(self, key: str, value: str) -> None:
        self.conn.execute(
            """
            INSERT INTO app_settings(key, value, updated_at)
            VALUES(?,?,?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at;
            """,
            (key, str(value), iso_now()),
        )
        self.conn.commit()

    def _get_setting_float(self, key: str, default: float) -> float:
        txt = self._get_setting_text(key)
        if txt is None:
            return float(default)
        try:
            return float(str(txt).replace(",", ".").strip())
        except Exception:
            return float(default)

    def get_global_fixed_defaults(self) -> Dict[str, float]:
        return dict(
            structure_month=self._get_setting_float("global_structure_month", 0.0),
            supplies_month=self._get_setting_float("global_supplies_month", 0.0),
            supplies_pct=self._get_setting_float("global_supplies_pct", 60.0),
            labor_month=self._get_setting_float("global_labor_month", 0.0),
            labor_pct=self._get_setting_float("global_labor_pct", 100.0),
        )

    def set_global_fixed_defaults(
        self,
        structure_month: float,
        supplies_month: float,
        supplies_pct: float,
        labor_month: float,
        labor_pct: float,
    ) -> None:
        if structure_month < 0 or supplies_month < 0 or labor_month < 0:
            raise ValueError("Los importes globales no pueden ser negativos")
        if not (0 <= supplies_pct <= 100):
            raise ValueError("% suministros global debe estar entre 0 y 100")
        if not (0 <= labor_pct <= 100):
            raise ValueError("% mano de obra global debe estar entre 0 y 100")

        self._set_setting_text("global_structure_month", fmt_money(float(structure_month)))
        self._set_setting_text("global_supplies_month", fmt_money(float(supplies_month)))
        self._set_setting_text("global_supplies_pct", fmt_money(float(supplies_pct)))
        self._set_setting_text("global_labor_month", fmt_money(float(labor_month)))
        self._set_setting_text("global_labor_pct", fmt_money(float(labor_pct)))

    def save_product(
        self,
        product_id: Optional[int],
        name: str,
        yield_units: float,
        unit_weight: Optional[float],
        notes: str,
        fixed_cost_per_batch: float = 0.0,
    ) -> int:
        now = iso_now()
        name = name.strip()
        notes = (notes or "").strip()
        if not name:
            raise ValueError("El nombre del producto no puede estar vacío")
        if yield_units <= 0:
            raise ValueError("Las unidades que salen (rendimiento) deben ser > 0")
        if unit_weight is not None and unit_weight <= 0:
            raise ValueError("El peso por unidad (si lo pones) debe ser > 0")
        if fixed_cost_per_batch < 0:
            raise ValueError("El coste fijo por tanda no puede ser negativo")

        cur = self.conn.cursor()
        if product_id is None:
            cur.execute(
                """
                INSERT INTO products(name, yield_units, unit_weight, notes, fixed_cost_per_batch, updated_at)
                VALUES(?,?,?,?,?,?);
                """,
                (name, yield_units, unit_weight, notes, fixed_cost_per_batch, now),
            )
            product_id = int(cur.lastrowid)
        else:
            if self.get_product(product_id) is None:
                raise ValueError("Producto no encontrado (quizá se borró)")
            cur.execute(
                """
                UPDATE products
                SET name=?, yield_units=?, unit_weight=?, notes=?, fixed_cost_per_batch=?, updated_at=?
                WHERE id=?;
                """,
                (name, yield_units, unit_weight, notes, fixed_cost_per_batch, now, product_id),
            )
        self.conn.commit()
        return product_id

    def delete_product(self, product_id: int) -> None:
        self.conn.execute("DELETE FROM products WHERE id=?;", (product_id,))
        self.conn.commit()

    # ---------- Recetas (líneas) ----------
    def clone_product(self, source_product_id: int, new_name: str) -> int:
        new_name = (new_name or "").strip()
        if not new_name:
            raise ValueError("El nombre del producto no puede estar vacío")

        source = self.get_product(source_product_id)
        if source is None:
            raise ValueError("Producto origen no encontrado")

        if self.conn.execute(
            "SELECT 1 FROM products WHERE name=? COLLATE NOCASE LIMIT 1;",
            (new_name,),
        ).fetchone():
            raise ValueError("Ya existe un producto con ese nombre.")

        now = iso_now()
        cols = self.conn.execute("PRAGMA table_info(products);").fetchall()
        col_names = {str(r["name"]) for r in cols}
        has_pvp_manual = "pvp_manual" in col_names

        cur = self.conn.cursor()
        try:
            if has_pvp_manual:
                cur.execute(
                    """
                    INSERT INTO products(
                        name, yield_units, unit_weight, notes, margin_pct, fixed_cost_per_batch, pvp_manual, updated_at
                    )
                    VALUES(?,?,?,?,?,?,?,?);
                    """,
                    (
                        new_name,
                        float(source["yield_units"]),
                        (None if source["unit_weight"] is None else float(source["unit_weight"])),
                        ("" if source["notes"] is None else str(source["notes"])),
                        (0.0 if source["margin_pct"] is None else float(source["margin_pct"])),
                        (0.0 if source["fixed_cost_per_batch"] is None else float(source["fixed_cost_per_batch"])),
                        (None if source["pvp_manual"] is None else float(source["pvp_manual"])),
                        now,
                    ),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO products(
                        name, yield_units, unit_weight, notes, margin_pct, fixed_cost_per_batch, updated_at
                    )
                    VALUES(?,?,?,?,?,?,?);
                    """,
                    (
                        new_name,
                        float(source["yield_units"]),
                        (None if source["unit_weight"] is None else float(source["unit_weight"])),
                        ("" if source["notes"] is None else str(source["notes"])),
                        (0.0 if source["margin_pct"] is None else float(source["margin_pct"])),
                        (0.0 if source["fixed_cost_per_batch"] is None else float(source["fixed_cost_per_batch"])),
                        now,
                    ),
                )

            new_product_id = int(cur.lastrowid)

            lines = self.conn.execute(
                """
                SELECT ingredient_id, qty
                FROM product_ingredients
                WHERE product_id=?;
                """,
                (source_product_id,),
            ).fetchall()
            for line in lines:
                cur.execute(
                    """
                    INSERT INTO product_ingredients(product_id, ingredient_id, qty)
                    VALUES(?,?,?);
                    """,
                    (new_product_id, int(line["ingredient_id"]), float(line["qty"])),
                )

            self.conn.commit()
            return new_product_id
        except sqlite3.IntegrityError as e:
            self.conn.rollback()
            if "products.name" in str(e):
                raise ValueError("Ya existe un producto con ese nombre.")
            raise
        except Exception:
            self.conn.rollback()
            raise

    def list_product_lines(self, product_id: int) -> List[sqlite3.Row]:
        return self.conn.execute(
            """
            SELECT pi.id as line_id, pi.qty,
                   i.id as ingredient_id, i.name as ingredient_name, i.unit, i.pack_qty, i.pack_price
            FROM product_ingredients pi
            JOIN ingredients i ON i.id = pi.ingredient_id
            WHERE pi.product_id=?
            ORDER BY i.name COLLATE NOCASE;
            """,
            (product_id,),
        ).fetchall()

    def upsert_product_line(self, product_id: int, ingredient_id: int, qty: float) -> None:
        if qty <= 0:
            raise ValueError("La cantidad debe ser > 0")
        self.conn.execute(
            """
            INSERT INTO product_ingredients(product_id, ingredient_id, qty)
            VALUES(?,?,?)
            ON CONFLICT(product_id, ingredient_id) DO UPDATE SET qty=excluded.qty;
            """,
            (product_id, ingredient_id, qty),
        )
        self.conn.commit()

    def delete_product_line_by_ingredient(self, product_id: int, ingredient_id: int) -> None:
        self.conn.execute(
            "DELETE FROM product_ingredients WHERE product_id=? AND ingredient_id=?;",
            (product_id, ingredient_id),
        )
        self.conn.commit()

    # ---------- Cálculo ----------
    def calculate_product_cost(self, product_id: int) -> Dict[str, Any]:
        product = self.get_product(product_id)
        if product is None:
            raise ValueError("Producto no encontrado")

        lines = self.list_product_lines(product_id)
        breakdown: List[Dict[str, Any]] = []
        total_ingredients = 0.0

        for r in lines:
            pack_qty = float(r["pack_qty"])
            pack_price = float(r["pack_price"])
            unit_cost = safe_div(pack_price, pack_qty)
            qty = float(r["qty"])
            line_cost = qty * unit_cost
            total_ingredients += line_cost
            breakdown.append(
                dict(
                    ingredient_id=int(r["ingredient_id"]),
                    ingredient_name=str(r["ingredient_name"]),
                    qty=qty,
                    unit=str(r["unit"]),
                    unit_cost=unit_cost,
                    line_cost=line_cost,
                )
            )

        fixed_cost_per_batch = float(product["fixed_cost_per_batch"]) if product["fixed_cost_per_batch"] is not None else 0.0
        if fixed_cost_per_batch:
            breakdown.append(
                dict(
                    ingredient_id=None,
                    ingredient_name="Coste fijo (tanda)",
                    qty=1.0,
                    unit="tanda",
                    unit_cost=fixed_cost_per_batch,
                    line_cost=fixed_cost_per_batch,
                )
            )

        total = total_ingredients + fixed_cost_per_batch
        yield_units = float(product["yield_units"])
        cost_per_unit = safe_div(total, yield_units)

        return dict(
            product_id=int(product["id"]),
            product_name=str(product["name"]),
            yield_units=yield_units,
            unit_weight=(float(product["unit_weight"]) if product["unit_weight"] is not None else None),
            margin_pct=(float(product["margin_pct"]) if product["margin_pct"] is not None else 0.0),
            pvp_manual=(float(product["pvp_manual"]) if product["pvp_manual"] is not None else None),
            fixed_cost_per_batch=fixed_cost_per_batch,
            total_ingredients_cost=total_ingredients,
            total_cost=total,
            cost_per_unit=cost_per_unit,
            breakdown=breakdown,
        )

    # ---------- Histórico de costes ----------
    def save_product_cost_history(self, product_id: int, total_cost: float, cost_per_unit: float) -> None:
        now = iso_now()
        self.conn.execute(
            """
            INSERT INTO product_cost_history(product_id, total_cost, cost_per_unit, created_at)
            VALUES(?,?,?,?);
            """,
            (product_id, total_cost, cost_per_unit, now),
        )
        self.conn.commit()
        self._trim_history("product_cost_history", "product_id", product_id, keep=4, order_col="created_at")

    def product_cost_history(self, product_id: int, limit: int = 4) -> List[sqlite3.Row]:
        return self.conn.execute(
            """
            SELECT * FROM product_cost_history
            WHERE product_id=?
            ORDER BY created_at DESC, id DESC
            LIMIT ?;
            """,
            (product_id, limit),
        ).fetchall()

    # ---------- Util ----------
    def _trim_history(self, table: str, fk_col: str, fk_val: int, keep: int, order_col: str) -> None:
        rows = self.conn.execute(
            f"SELECT id FROM {table} WHERE {fk_col}=? ORDER BY {order_col} DESC, id DESC;",
            (fk_val,),
        ).fetchall()
        if len(rows) <= keep:
            return
        ids_to_delete = [int(r["id"]) for r in rows[keep:]]
        q = ",".join(["?"] * len(ids_to_delete))
        self.conn.execute(f"DELETE FROM {table} WHERE id IN ({q});", ids_to_delete)
        self.conn.commit()


# ---------------------------------------------------------------------------
# Pestana: Ingredientes
# ---------------------------------------------------------------------------

class IngredientsTab(ttk.Frame):
    def __init__(self, master: ttk.Notebook, db: DB, on_change, set_status):
        super().__init__(master)
        self.db = db
        self.on_change = on_change
        self.set_status = set_status
        self.current_id: Optional[int] = None
        self.search_var = tk.StringVar()
        self._all_rows: List[sqlite3.Row] = []

        self.columnconfigure(0, weight=2)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        # --- Card izquierda: Listado ---
        left_card = ttk.LabelFrame(self, text=" Listado de ingredientes ", style="Card.TLabelframe")
        left_card.grid(row=0, column=0, sticky="nsew", padx=(12, 6), pady=12)
        left_card.columnconfigure(0, weight=1)
        left_card.rowconfigure(1, weight=1)

        search_ing_frame = ttk.Frame(left_card)
        search_ing_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        search_ing_frame.columnconfigure(1, weight=1)
        ttk.Label(search_ing_frame, text="Buscar").grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.search_entry = ttk.Entry(search_ing_frame, textvariable=self.search_var)
        self.search_entry.grid(row=0, column=1, sticky="ew")
        self.search_info_var = tk.StringVar(value="")
        ttk.Label(search_ing_frame, textvariable=self.search_info_var, style="Hint.TLabel").grid(
            row=0, column=2, sticky="e", padx=(8, 0)
        )

        cols = ("name", "unit", "pack_qty", "pack_price", "unit_cost", "updated_at")
        self.tree = ttk.Treeview(left_card, columns=cols, show="headings", height=18)
        self.tree.heading("name", text="Ingrediente")
        self.tree.heading("unit", text="Unidad")
        self.tree.heading("pack_qty", text="Cant. pack")
        self.tree.heading("pack_price", text="Precio pack")
        self.tree.heading("unit_cost", text="\u20ac/unidad")
        self.tree.heading("updated_at", text="\u00dalt. actualizaci\u00f3n")
        self.tree.column("name", width=170, minwidth=100)
        self.tree.column("unit", width=55, anchor="center", minwidth=40)
        self.tree.column("pack_qty", width=80, anchor="e", minwidth=60)
        self.tree.column("pack_price", width=95, anchor="e", minwidth=70)
        self.tree.column("unit_cost", width=85, anchor="e", minwidth=60)
        self.tree.column("updated_at", width=130, anchor="center", minwidth=100)
        self.tree.grid(row=1, column=0, sticky="nsew")
        setup_tree_tags(self.tree)

        sb = ttk.Scrollbar(left_card, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.grid(row=1, column=1, sticky="ns")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.search_var.trace_add("write", self._on_search_changed)

        # --- Card derecha: Detalle / Edicion ---
        right_card = ttk.LabelFrame(self, text=" Detalle / Edici\u00f3n ", style="Card.TLabelframe")
        right_card.grid(row=0, column=1, sticky="nsew", padx=(6, 12), pady=12)
        right_card.columnconfigure(1, weight=1)

        self.name_var = tk.StringVar()
        self.unit_var = tk.StringVar(value="g")
        self.pack_qty_var = tk.StringVar()
        self.pack_price_var = tk.StringVar()
        self.unit_cost_var = tk.StringVar(value="\u2014")

        r = 0
        ttk.Label(right_card, text="Nombre").grid(row=r, column=0, sticky="w", pady=6, padx=(0, 8))
        ttk.Entry(right_card, textvariable=self.name_var).grid(row=r, column=1, sticky="ew", pady=6)

        r += 1
        ttk.Label(right_card, text="Unidad (g/ml/ud)").grid(row=r, column=0, sticky="w", pady=6, padx=(0, 8))
        ttk.Entry(right_card, textvariable=self.unit_var, width=10).grid(row=r, column=1, sticky="w", pady=6)

        r += 1
        ttk.Label(right_card, text="Cantidad pack").grid(row=r, column=0, sticky="w", pady=6, padx=(0, 8))
        e_qty = ttk.Entry(right_card, textvariable=self.pack_qty_var)
        e_qty.grid(row=r, column=1, sticky="ew", pady=6)
        e_qty.bind("<KeyRelease>", lambda e: self._update_unit_cost_preview())

        r += 1
        ttk.Label(right_card, text="Precio pack (\u20ac)").grid(row=r, column=0, sticky="w", pady=6, padx=(0, 8))
        e_price = ttk.Entry(right_card, textvariable=self.pack_price_var)
        e_price.grid(row=r, column=1, sticky="ew", pady=6)
        e_price.bind("<KeyRelease>", lambda e: self._update_unit_cost_preview())

        r += 1
        ttk.Label(right_card, text="Coste por unidad").grid(row=r, column=0, sticky="w", pady=6, padx=(0, 8))
        ttk.Label(right_card, textvariable=self.unit_cost_var, style="Bold.TLabel").grid(row=r, column=1, sticky="w", pady=6)

        # Botones principales
        r += 1
        btns = ttk.Frame(right_card)
        btns.grid(row=r, column=0, columnspan=2, sticky="ew", pady=(14, 2))
        ttk.Button(btns, text="\u2795 Nuevo", command=self.new_ingredient).grid(row=0, column=0, padx=(0, 4))
        ttk.Button(btns, text="\U0001f4be Guardar", style="Accent.TButton", command=self.save_ingredient).grid(row=0, column=1, padx=4)
        ttk.Button(btns, text="\U0001f5d1 Borrar", command=self.delete_ingredient).grid(row=0, column=2, padx=4)

        # Botones secundarios
        r += 1
        btns2_ing = ttk.Frame(right_card)
        btns2_ing.grid(row=r, column=0, columnspan=2, sticky="ew", pady=(2, 6))
        ttk.Button(btns2_ing, text="\U0001f4cb Hist\u00f3rico precios", command=self.show_history).grid(row=0, column=0, padx=(0, 4))
        ttk.Button(btns2_ing, text="\U0001f50e Ver impacto en productos", command=self.show_impact_in_products).grid(row=0, column=1, padx=4)
        ttk.Button(btns2_ing, text="\U0001f4e5 Importar CSV", command=self.import_ingredients_csv).grid(row=0, column=2, padx=4)
        ttk.Button(btns2_ing, text="\U0001f4c4 Plantilla CSV", command=self.export_ingredients_template_csv).grid(
            row=1, column=0, padx=(0, 4), pady=(4, 0), sticky="w"
        )

        # Ayuda
        r += 1
        hint = (
            "Tip: usa siempre unidades base.\n"
            "Ej: 1 kg harina por 1,60 \u20ac \u2192 unidad=g, cant pack=1000, precio=1,60.\n"
            "Para unidades: unidad=ud, cantidad pack=1 (o 12 si docena)."
        )
        ttk.Label(right_card, text=hint, justify="left", style="Hint.TLabel", wraplength=320).grid(
            row=r, column=0, columnspan=2, sticky="w", pady=(12, 0)
        )

        self.refresh()

    def _on_search_changed(self, *_args: Any) -> None:
        self.refresh()

    def refresh(self) -> None:
        selected_id = str(self.current_id) if self.current_id is not None else None
        self._all_rows = self.db.list_ingredients()
        q = normalize_search_text(self.search_var.get())
        if q:
            rows = [
                r for r in self._all_rows
                if q in normalize_search_text(str(r["name"])) or q in normalize_search_text(str(r["unit"]))
            ]
            self.search_info_var.set(f"{len(rows)} / {len(self._all_rows)}")
        else:
            rows = self._all_rows
            self.search_info_var.set(f"{len(rows)}")

        for i in self.tree.get_children():
            self.tree.delete(i)

        for r in rows:
            pack_qty = float(r["pack_qty"])
            pack_price = float(r["pack_price"])
            unit_cost = safe_div(pack_price, pack_qty)
            updated = str(r["updated_at"])[:16] if r["updated_at"] else ""
            self.tree.insert(
                "", "end",
                iid=str(r["id"]),
                values=(
                    r["name"],
                    r["unit"],
                    fmt_money(pack_qty),
                    f"{fmt_money(pack_price)} \u20ac",
                    f"{fmt_money(unit_cost)} \u20ac",
                    updated,
                ),
            )
        apply_stripes(self.tree)

        if selected_id and self.tree.exists(selected_id):
            self.tree.selection_set(selected_id)
            self.tree.focus(selected_id)
            self.tree.see(selected_id)
            self._on_select()
        self._update_unit_cost_preview()

    def _on_select(self, event=None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        ingredient_id = int(sel[0])
        row = self.db.get_ingredient(ingredient_id)
        if row is None:
            return
        self.current_id = ingredient_id
        self.name_var.set(row["name"])
        self.unit_var.set(row["unit"])
        self.pack_qty_var.set(fmt_money(float(row["pack_qty"])))
        self.pack_price_var.set(fmt_money(float(row["pack_price"])))
        self._update_unit_cost_preview()

    def new_ingredient(self) -> None:
        self.current_id = None
        self.tree.selection_remove(self.tree.selection())
        self.name_var.set("")
        self.unit_var.set("g")
        self.pack_qty_var.set("")
        self.pack_price_var.set("")
        self.unit_cost_var.set("\u2014")

    def _update_unit_cost_preview(self) -> None:
        try:
            qty = parse_float(self.pack_qty_var.get(), "Cantidad pack")
            price = parse_float(self.pack_price_var.get(), "Precio pack")
            self.unit_cost_var.set(f"{fmt_money(safe_div(price, qty))} \u20ac/unidad")
        except Exception:
            self.unit_cost_var.set("\u2014")

    def save_ingredient(self) -> None:
        try:
            name = self.name_var.get()
            unit = self.unit_var.get()
            pack_qty = parse_float(self.pack_qty_var.get(), "Cantidad pack")
            pack_price = parse_float(self.pack_price_var.get(), "Precio pack")
            new_id = self.db.save_ingredient(self.current_id, name, unit, pack_qty, pack_price)
            self.current_id = new_id
            self.refresh()
            self.tree.selection_set(str(new_id))
            self.on_change()
            self.set_status("\u2713 Ingrediente guardado correctamente")
        except sqlite3.IntegrityError:
            messagebox.showerror(APP_NAME, "Ya existe un ingrediente con ese nombre.")
            self.set_status("\u2717 Error: nombre duplicado")
        except ValueError as e:
            messagebox.showerror(APP_NAME, str(e))
            self.set_status(f"\u2717 {e}")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error al guardar: {e}")

    def export_ingredients_template_csv(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Guardar plantilla CSV",
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            initialdir=get_data_dir(),
            initialfile="ingredientes_plantilla.csv",
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as f:
                f.write("sep=;\n")
                writer = csv.writer(f, delimiter=";", lineterminator="\n")
                writer.writerow(["name", "unit", "pack_qty", "pack_price"])
                writer.writerow(["Harina de trigo", "g", "1000", "1,60"])
                writer.writerow(["Leche entera", "ml", "1000", "1,25"])
                writer.writerow(["Huevo talla M", "ud", "12", "2,10"])
            self.set_status(f"\u2713 Plantilla CSV guardada: {os.path.basename(path)}")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error al guardar plantilla: {e}")

    def import_ingredients_csv(self) -> None:
        path = filedialog.askopenfilename(
            title="Importar ingredientes CSV",
            filetypes=[("CSV", "*.csv"), ("Todos", "*.*")],
            initialdir=get_data_dir(),
        )
        if not path:
            return

        required = ("name", "unit", "pack_qty", "pack_price")
        created = 0
        updated = 0
        errors: List[str] = []

        try:
            with open(path, "r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f, delimiter=";")
                if not reader.fieldnames:
                    raise ValueError("CSV sin cabecera")

                header_map: Dict[str, str] = {}
                for h in reader.fieldnames:
                    if h is None:
                        continue
                    header_map[h.strip().lower()] = h

                missing = [k for k in required if k not in header_map]
                if missing:
                    raise ValueError(
                        "Faltan columnas en cabecera: " + ", ".join(missing) +
                        ". Debe incluir: name;unit;pack_qty;pack_price"
                    )

                for line_no, row in enumerate(reader, start=2):
                    try:
                        if row is None:
                            continue
                        if all((str(v).strip() if v is not None else "") == "" for v in row.values()):
                            continue

                        name = str(row.get(header_map["name"], "") or "").strip()
                        unit = str(row.get(header_map["unit"], "") or "").strip()
                        pack_qty = parse_float(row.get(header_map["pack_qty"], ""), f"Fila {line_no} pack_qty")
                        pack_price = parse_float(row.get(header_map["pack_price"], ""), f"Fila {line_no} pack_price")

                        existing = self.db.get_ingredient_by_name(name)
                        ingredient_id = int(existing["id"]) if existing is not None else None
                        self.db.save_ingredient(ingredient_id, name, unit, pack_qty, pack_price)
                        if ingredient_id is None:
                            created += 1
                        else:
                            updated += 1
                    except Exception as e:
                        errors.append(f"Fila {line_no}: {e}")

            if created or updated:
                self.refresh()
                self.on_change()

            msg = f"Importaci\u00f3n completada.\nCreados: {created}\nActualizados: {updated}"
            if errors:
                preview = "\n".join(f"- {x}" for x in errors[:5])
                msg += f"\nErrores: {len(errors)}\n\nPrimeros errores:\n{preview}"
                messagebox.showwarning(APP_NAME, msg)
            else:
                messagebox.showinfo(APP_NAME, msg)
            self.set_status(f"\u2713 CSV importado: {created} creados, {updated} actualizados")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error al importar CSV: {e}")

    def delete_ingredient(self) -> None:
        if self.current_id is None:
            self.set_status("\u2139 Selecciona un ingrediente para borrarlo")
            return
        row = self.db.get_ingredient(self.current_id)
        ing_name = str(row["name"]) if row is not None else "(desconocido)"
        if not messagebox.askyesno(APP_NAME, f"\u00bfBorrar ingrediente \"{ing_name}\"?"):
            return
        try:
            self.db.delete_ingredient(self.current_id)
            self.new_ingredient()
            self.refresh()
            self.on_change()
            self.set_status("\u2713 Ingrediente eliminado")
        except ValueError as e:
            messagebox.showerror(APP_NAME, str(e))
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error al borrar: {e}")

    def show_history(self) -> None:
        if self.current_id is None:
            self.set_status("\u2139 Selecciona un ingrediente para ver el historico")
            return
        rows = self.db.ingredient_history(self.current_id, limit=4)
        if not rows:
            self.set_status("\u2139 Sin historico de precios todavia")
            return

        top = tk.Toplevel(self)
        top.title("Hist\u00f3rico de precios (\u00faltimos 4)")
        top.geometry("560x280")
        top.minsize(400, 200)
        top.grab_set()

        frame = ttk.LabelFrame(top, text=" Hist\u00f3rico de precios ", style="Card.TLabelframe")
        frame.pack(fill="both", expand=True, padx=12, pady=12)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        cols = ("changed_at", "pack_qty", "pack_price", "unit_cost")
        tv = ttk.Treeview(frame, columns=cols, show="headings")
        tv.heading("changed_at", text="Fecha")
        tv.heading("pack_qty", text="Cant. pack")
        tv.heading("pack_price", text="Precio pack")
        tv.heading("unit_cost", text="\u20ac/unidad")
        tv.column("changed_at", width=150)
        tv.column("pack_qty", width=90, anchor="e")
        tv.column("pack_price", width=110, anchor="e")
        tv.column("unit_cost", width=100, anchor="e")
        tv.grid(row=0, column=0, sticky="nsew")
        setup_tree_tags(tv)

        sb = ttk.Scrollbar(frame, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.grid(row=0, column=1, sticky="ns")

        for r in rows:
            unit_cost = safe_div(float(r["pack_price"]), float(r["pack_qty"]))
            tv.insert("", "end", values=(
                str(r["changed_at"])[:16],
                fmt_money(float(r["pack_qty"])),
                f"{fmt_money(float(r['pack_price']))} \u20ac",
                f"{fmt_money(unit_cost)} \u20ac",
            ))
        apply_stripes(tv)

        ttk.Button(top, text="Cerrar", command=top.destroy).pack(pady=(0, 10))


    def show_impact_in_products(self) -> None:
        if self.current_id is None:
            self.set_status("\u2139 Selecciona un ingrediente para ver su impacto")
            return

        ingredient = self.db.get_ingredient(self.current_id)
        if ingredient is None:
            messagebox.showerror(APP_NAME, "Ingrediente no encontrado.")
            return

        previous = self.db.get_previous_ingredient_price(self.current_id)
        if previous is None:
            self.set_status("\u2139 No hay precio anterior en el historico")
            return

        rows = self.db.products_using_ingredient(self.current_id)
        if not rows:
            self.set_status("\u2139 No hay productos que usen este ingrediente")
            return

        old_pack_qty, old_pack_price = previous
        new_unit_cost = safe_div(float(ingredient["pack_price"]), float(ingredient["pack_qty"]))
        old_unit_cost = safe_div(float(old_pack_price), float(old_pack_qty))

        impacts: List[Dict[str, Any]] = []
        for r in rows:
            qty_in_recipe = float(r["qty_in_recipe"])
            yield_units = float(r["yield_units"])
            delta_total_batch = qty_in_recipe * (new_unit_cost - old_unit_cost)
            delta_per_unit = safe_div(delta_total_batch, yield_units)

            calc = self.db.calculate_product_cost(int(r["product_id"]))
            cost_new_unit = float(calc["cost_per_unit"])
            cost_old_unit = cost_new_unit - delta_per_unit
            cost_new_total = float(calc["total_cost"])
            cost_old_total = cost_new_total - delta_total_batch

            impacts.append(
                dict(
                    product_name=str(r["product_name"]),
                    qty_in_recipe=qty_in_recipe,
                    cost_old_unit=cost_old_unit,
                    cost_new_unit=cost_new_unit,
                    cost_old_total=cost_old_total,
                    cost_new_total=cost_new_total,
                    delta_per_unit=delta_per_unit,
                    delta_total_batch=delta_total_batch,
                )
            )

        impacts.sort(key=lambda x: abs(float(x["delta_per_unit"])), reverse=True)

        top = tk.Toplevel(self)
        top.title(f"Impacto de \u00ab{ingredient['name']}\u00bb en productos")
        top.geometry("980x480")
        top.minsize(840, 340)
        top.grab_set()

        # Contexto: que precio cambio
        info_frame = ttk.Frame(top, padding=(14, 10, 14, 0))
        info_frame.pack(fill="x")
        price_change_sign = "\u2191" if new_unit_cost > old_unit_cost else "\u2193"
        ttk.Label(info_frame, text=f"Ingrediente:  {ingredient['name']}  ({ingredient['unit']})", style="Subheader.TLabel").pack(anchor="w")
        ttk.Label(
            info_frame,
            text=f"Precio anterior: {fmt_money(old_unit_cost)} \u20ac/{ingredient['unit']}    {price_change_sign}    "
                 f"Precio actual: {fmt_money(new_unit_cost)} \u20ac/{ingredient['unit']}",
            style="Hint.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        frame = ttk.LabelFrame(top, text=" Productos afectados ", style="Card.TLabelframe")
        frame.pack(fill="both", expand=True, padx=12, pady=(8, 12))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        cols = ("product", "qty_recipe", "cost_before", "cost_now", "diff_unit", "diff_batch")
        tv = ttk.Treeview(frame, columns=cols, show="headings")
        tv.heading("product", text="Producto")
        tv.heading("qty_recipe", text="Cant. en receta")
        tv.heading("cost_before", text="Coste/ud anterior")
        tv.heading("cost_now", text="Coste/ud actual")
        tv.heading("diff_unit", text="Variaci\u00f3n/ud")
        tv.heading("diff_batch", text="Variaci\u00f3n/tanda")
        tv.column("product", width=220, minwidth=140)
        tv.column("qty_recipe", width=120, anchor="e", minwidth=90)
        tv.column("cost_before", width=130, anchor="e", minwidth=100)
        tv.column("cost_now", width=130, anchor="e", minwidth=100)
        tv.column("diff_unit", width=120, anchor="e", minwidth=90)
        tv.column("diff_batch", width=130, anchor="e", minwidth=100)
        tv.grid(row=0, column=0, sticky="nsew")
        setup_tree_tags(tv)

        sb = ttk.Scrollbar(frame, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.grid(row=0, column=1, sticky="ns")

        for item in impacts:
            delta_unit = float(item["delta_per_unit"])
            delta_batch = float(item["delta_total_batch"])
            sign_u = "+" if delta_unit > 0 else ""
            sign_b = "+" if delta_batch > 0 else ""
            tv.insert(
                "",
                "end",
                values=(
                    item["product_name"],
                    f"{fmt_money(float(item['qty_in_recipe']))} {ingredient['unit']}",
                    fmt_euro(float(item["cost_old_unit"])),
                    fmt_euro(float(item["cost_new_unit"])),
                    f"{sign_u}{fmt_money(delta_unit)} \u20ac",
                    f"{sign_b}{fmt_money(delta_batch)} \u20ac",
                ),
            )
        apply_stripes(tv)

        ttk.Button(top, text="Cerrar", command=top.destroy).pack(pady=(0, 10))


# ---------------------------------------------------------------------------
# Dialogo: linea de receta
# ---------------------------------------------------------------------------

class ProductLineDialog(tk.Toplevel):
    def __init__(self, master, title: str, ingredient_choices: List[Tuple[int, str, str]],
                 initial_ingredient_id: Optional[int] = None, initial_qty: Optional[float] = None):
        super().__init__(master)
        self.title(title)
        self.resizable(False, False)
        self.grab_set()

        self.result: Optional[Tuple[int, float]] = None
        self.ingredient_choices = ingredient_choices

        self.var_search = tk.StringVar()
        self.var_ing = tk.StringVar()
        self.var_qty = tk.StringVar()

        display = []
        self.display_to_id: Dict[str, int] = {}
        self.id_to_display: Dict[int, str] = {}
        for ing_id, name, unit in ingredient_choices:
            label = f"{name} ({unit})"
            display.append(label)
            self.display_to_id[label] = ing_id
            self.id_to_display[ing_id] = label
        self.all_display = display

        frame = ttk.Frame(self, padding=14)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Buscar").grid(row=0, column=0, sticky="w", pady=8, padx=(0, 10))
        self.search_entry = ttk.Entry(frame, textvariable=self.var_search, width=40)
        self.search_entry.grid(row=0, column=1, sticky="ew", pady=8)

        ttk.Label(frame, text="Ingrediente").grid(row=1, column=0, sticky="w", pady=8, padx=(0, 10))
        self.cb = ttk.Combobox(frame, textvariable=self.var_ing, values=display, state="readonly", width=40)
        self.cb.grid(row=1, column=1, sticky="ew", pady=8)

        ttk.Label(frame, text="Cantidad (misma unidad)").grid(row=2, column=0, sticky="w", pady=8, padx=(0, 10))
        ttk.Entry(frame, textvariable=self.var_qty, width=20).grid(row=2, column=1, sticky="w", pady=8)

        btns = ttk.Frame(frame)
        btns.grid(row=3, column=0, columnspan=2, sticky="e", pady=(14, 4))
        ttk.Button(btns, text="Cancelar", command=self._cancel).grid(row=0, column=0, padx=4)
        ttk.Button(btns, text="Aceptar", style="Accent.TButton", command=self._ok).grid(row=0, column=1, padx=(4, 0))

        self.var_search.trace_add("write", self._on_search_change)

        if initial_ingredient_id is not None and initial_ingredient_id in self.id_to_display:
            selected = self.id_to_display[initial_ingredient_id]
            self.var_ing.set(selected)
            self.cb.configure(values=[selected])
            self.cb.configure(state="disabled")
            self.search_entry.configure(state="disabled")
        elif display:
            self.var_ing.set(display[0])

        if initial_qty is not None:
            self.var_qty.set(fmt_money(initial_qty))

        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self._cancel())

        self.update_idletasks()
        try:
            x = master.winfo_rootx() + 80
            y = master.winfo_rooty() + 80
            self.geometry(f"+{x}+{y}")
        except Exception:
            pass

        if initial_ingredient_id is None:
            self.search_entry.focus_set()

    @staticmethod
    def _normalize_text(text: str) -> str:
        return normalize_search_text(text)

    def _on_search_change(self, *_args: Any) -> None:
        if str(self.cb.cget("state")) == "disabled":
            return
        query = self._normalize_text(self.var_search.get().strip())
        if not query:
            filtered = self.all_display
        else:
            filtered = [label for label in self.all_display if query in self._normalize_text(label)]

        current = self.var_ing.get()
        self.cb.configure(values=filtered)
        if current in filtered:
            return
        self.var_ing.set(filtered[0] if filtered else "")

    def _ok(self) -> None:
        try:
            disp = self.var_ing.get()
            if disp not in self.display_to_id:
                if self.var_search.get().strip():
                    messagebox.showerror(APP_NAME, "No hay ingredientes que coincidan con la búsqueda.")
                else:
                    messagebox.showerror(APP_NAME, "Selecciona un ingrediente.")
                return
            ing_id = self.display_to_id[disp]
            qty = parse_float(self.var_qty.get(), "Cantidad")
            if qty <= 0:
                messagebox.showerror(APP_NAME, "La cantidad debe ser > 0")
                return
            self.result = (ing_id, qty)
            self.destroy()
        except ValueError as e:
            messagebox.showerror(APP_NAME, str(e))

    def _cancel(self) -> None:
        self.result = None
        self.destroy()


class GlobalFixedDefaultsDialog(tk.Toplevel):
    """Configura costes fijos globales para usar por defecto en todos los productos."""

    def __init__(self, master, initial_defaults: Dict[str, float]):
        super().__init__(master)
        self.title("Costes fijos globales (por defecto)")
        self.resizable(False, False)
        self.grab_set()
        self.result: Optional[Dict[str, float]] = None

        self.var_structure = tk.StringVar(value=fmt_money(float(initial_defaults.get("structure_month", 0.0))))
        self.var_supplies = tk.StringVar(value=fmt_money(float(initial_defaults.get("supplies_month", 0.0))))
        self.var_supplies_pct = tk.StringVar(value=fmt_money(float(initial_defaults.get("supplies_pct", 60.0))))
        self.var_labor = tk.StringVar(value=fmt_money(float(initial_defaults.get("labor_month", 0.0))))
        self.var_labor_pct = tk.StringVar(value=fmt_money(float(initial_defaults.get("labor_pct", 100.0))))
        self.var_total_month = tk.StringVar(value="\u2014")
        self.var_note = tk.StringVar(value="Estos valores se aplican por defecto a todos los productos.")

        frame = ttk.Frame(self, padding=14)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)

        ttk.Label(
            frame,
            text="Define una sola vez alquiler, suministros y mano de obra mensual.",
            style="Hint.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        ttk.Label(frame, text="Estructura y otros fijos (€/mes)").grid(row=1, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(frame, textvariable=self.var_structure, width=14).grid(row=1, column=1, sticky="w", pady=4)

        ttk.Label(frame, text="Suministros (luz/agua/gas) €/mes").grid(row=2, column=0, sticky="w", pady=4, padx=(0, 8))
        sup = ttk.Frame(frame)
        sup.grid(row=2, column=1, sticky="w", pady=4)
        ttk.Entry(sup, textvariable=self.var_supplies, width=10).grid(row=0, column=0)
        ttk.Label(sup, text="% a produccion").grid(row=0, column=1, padx=(8, 6))
        ttk.Entry(sup, textvariable=self.var_supplies_pct, width=6).grid(row=0, column=2)

        ttk.Label(frame, text="Mano de obra total (€/mes)").grid(row=3, column=0, sticky="w", pady=4, padx=(0, 8))
        lab = ttk.Frame(frame)
        lab.grid(row=3, column=1, sticky="w", pady=4)
        ttk.Entry(lab, textvariable=self.var_labor, width=10).grid(row=0, column=0)
        ttk.Label(lab, text="% a produccion").grid(row=0, column=1, padx=(8, 6))
        ttk.Entry(lab, textvariable=self.var_labor_pct, width=6).grid(row=0, column=2)

        ttk.Separator(frame, orient="horizontal").grid(row=4, column=0, columnspan=2, sticky="ew", pady=8)
        ttk.Label(frame, text="Total mensual imputado a produccion").grid(row=5, column=0, sticky="w", pady=2, padx=(0, 8))
        ttk.Label(frame, textvariable=self.var_total_month, style="Bold.TLabel").grid(row=5, column=1, sticky="w", pady=2)
        ttk.Label(frame, textvariable=self.var_note, style="Hint.TLabel", wraplength=520, justify="left").grid(
            row=6, column=0, columnspan=2, sticky="w", pady=(6, 0)
        )

        btns = ttk.Frame(frame)
        btns.grid(row=7, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(btns, text="Cancelar", command=self._cancel).grid(row=0, column=0, padx=4)
        ttk.Button(btns, text="Guardar globales", style="Accent.TButton", command=self._ok).grid(row=0, column=1, padx=(4, 0))

        for v in (self.var_structure, self.var_supplies, self.var_supplies_pct, self.var_labor, self.var_labor_pct):
            v.trace_add("write", self._on_change)

        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self._cancel())

        self.update_idletasks()
        try:
            x = master.winfo_rootx() + 60
            y = master.winfo_rooty() + 60
            self.geometry(f"+{x}+{y}")
        except Exception:
            pass

        self._recalculate_preview()

    def _compute(self, strict: bool) -> Optional[Dict[str, float]]:
        try:
            structure = parse_float(self.var_structure.get(), "Estructura global")
            supplies = parse_float(self.var_supplies.get(), "Suministros global")
            supplies_pct = parse_float(self.var_supplies_pct.get(), "% suministros global")
            labor = parse_float(self.var_labor.get(), "Mano de obra global")
            labor_pct = parse_float(self.var_labor_pct.get(), "% mano de obra global")
        except ValueError:
            if strict:
                raise
            return None

        if structure < 0 or supplies < 0 or labor < 0:
            raise ValueError("Los importes globales no pueden ser negativos")
        if not (0 <= supplies_pct <= 100):
            raise ValueError("% suministros global debe estar entre 0 y 100")
        if not (0 <= labor_pct <= 100):
            raise ValueError("% mano de obra global debe estar entre 0 y 100")

        total_month = structure + supplies * (supplies_pct / 100.0) + labor * (labor_pct / 100.0)
        return dict(
            structure_month=structure,
            supplies_month=supplies,
            supplies_pct=supplies_pct,
            labor_month=labor,
            labor_pct=labor_pct,
            total_month=total_month,
        )

    def _recalculate_preview(self) -> None:
        try:
            data = self._compute(strict=False)
            if data is None:
                self.var_total_month.set("\u2014")
                self.var_note.set("Rellena los campos para ver el total imputado.")
                return
            self.var_total_month.set(fmt_euro(float(data["total_month"])))
            self.var_note.set("Esto se usara por defecto en la calculadora de coste fijo por tanda.")
        except Exception as e:
            self.var_total_month.set("\u2014")
            self.var_note.set(str(e))

    def _on_change(self, *_args: Any) -> None:
        self._recalculate_preview()

    def _ok(self) -> None:
        try:
            data = self._compute(strict=True)
            if data is None:
                messagebox.showerror(APP_NAME, "No se pudo guardar la configuracion global.")
                return
            self.result = data
            self.destroy()
        except ValueError as e:
            messagebox.showerror(APP_NAME, str(e))

    def _cancel(self) -> None:
        self.result = None
        self.destroy()


class FixedCostDialog(tk.Toplevel):
    """Calculadora simple para estimar coste fijo por tanda."""

    def __init__(
        self,
        master,
        initial_batch_cost: Optional[float] = None,
        initial_yield_units: Optional[float] = None,
        global_defaults: Optional[Dict[str, float]] = None,
    ):
        super().__init__(master)
        self.title("Calculadora de coste fijo por tanda")
        self.resizable(False, False)
        self.grab_set()
        self.result: Optional[float] = None

        d = global_defaults or {}
        self.var_structure = tk.StringVar(value=fmt_money(float(d.get("structure_month", 0.0))))
        self.var_supplies = tk.StringVar(value=fmt_money(float(d.get("supplies_month", 0.0))))
        self.var_supplies_pct = tk.StringVar(value=fmt_money(float(d.get("supplies_pct", 60.0))))
        self.var_labor = tk.StringVar(value=fmt_money(float(d.get("labor_month", 0.0))))
        self.var_labor_pct = tk.StringVar(value=fmt_money(float(d.get("labor_pct", 100.0))))
        self.var_hours_month = tk.StringVar(value="80")
        self.var_hours_batch = tk.StringVar(value="2")
        self.var_extra_batch = tk.StringVar(value="0")
        self.var_yield_units = tk.StringVar(
            value=fmt_money(initial_yield_units) if (initial_yield_units is not None and initial_yield_units > 0) else ""
        )

        self.var_supplies_prod = tk.StringVar(value="\u2014")
        self.var_labor_prod = tk.StringVar(value="\u2014")
        self.var_total_month = tk.StringVar(value="\u2014")
        self.var_hour_rate = tk.StringVar(value="\u2014")
        self.var_batch_cost = tk.StringVar(value="\u2014")
        self.var_unit_cost = tk.StringVar(value="\u2014")
        self.var_note = tk.StringVar(value="Se han precargado los costes globales. Rellena horas y extras para calcular.")
        self.var_current_batch = tk.StringVar(
            value=(fmt_euro(initial_batch_cost) if (initial_batch_cost is not None and initial_batch_cost >= 0) else "\u2014")
        )

        frame = ttk.Frame(self, padding=14)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)

        expenses = ttk.LabelFrame(frame, text=" Gastos mensuales ", style="Card.TLabelframe")
        expenses.grid(row=0, column=0, sticky="ew")
        expenses.columnconfigure(1, weight=1)
        ttk.Label(
            expenses,
            text="Incluye aqui alquiler/seguros/papeleria fija en estructura.",
            style="Hint.TLabel",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))

        ttk.Label(expenses, text="Estructura y otros fijos (€/mes)").grid(row=1, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(expenses, textvariable=self.var_structure, width=14).grid(row=1, column=1, sticky="w", pady=4)

        ttk.Label(expenses, text="Suministros (luz/agua/gas) €/mes").grid(row=2, column=0, sticky="w", pady=4, padx=(0, 8))
        supplies_row = ttk.Frame(expenses)
        supplies_row.grid(row=2, column=1, sticky="w", pady=4)
        ttk.Entry(supplies_row, textvariable=self.var_supplies, width=10).grid(row=0, column=0)
        ttk.Label(supplies_row, text="% a produccion").grid(row=0, column=1, padx=(8, 6))
        ttk.Entry(supplies_row, textvariable=self.var_supplies_pct, width=6).grid(row=0, column=2)

        ttk.Label(expenses, text="Mano de obra total (€/mes)").grid(row=3, column=0, sticky="w", pady=4, padx=(0, 8))
        labor_row = ttk.Frame(expenses)
        labor_row.grid(row=3, column=1, sticky="w", pady=4)
        ttk.Entry(labor_row, textvariable=self.var_labor, width=10).grid(row=0, column=0)
        ttk.Label(labor_row, text="% a produccion").grid(row=0, column=1, padx=(8, 6))
        ttk.Entry(labor_row, textvariable=self.var_labor_pct, width=6).grid(row=0, column=2)

        capacity = ttk.LabelFrame(frame, text=" Capacidad y tanda ", style="Card.TLabelframe")
        capacity.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        capacity.columnconfigure(1, weight=1)

        ttk.Label(capacity, text="Horas productivas al mes").grid(row=0, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(capacity, textvariable=self.var_hours_month, width=12).grid(row=0, column=1, sticky="w", pady=4)
        ttk.Label(capacity, text="Horas de esta tanda").grid(row=1, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(capacity, textvariable=self.var_hours_batch, width=12).grid(row=1, column=1, sticky="w", pady=4)
        ttk.Label(capacity, text="Extra fijo de esta tanda (\u20ac)").grid(row=2, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(capacity, textvariable=self.var_extra_batch, width=12).grid(row=2, column=1, sticky="w", pady=4)
        ttk.Label(capacity, text="Uds/tanda (opcional)").grid(row=3, column=0, sticky="w", pady=4, padx=(0, 8))
        ttk.Entry(capacity, textvariable=self.var_yield_units, width=12).grid(row=3, column=1, sticky="w", pady=4)

        result = ttk.LabelFrame(frame, text=" Resultado recomendado ", style="Card.TLabelframe")
        result.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        result.columnconfigure(1, weight=1)

        ttk.Label(result, text="Suministros imputados").grid(row=0, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Label(result, textvariable=self.var_supplies_prod).grid(row=0, column=1, sticky="w", pady=3)
        ttk.Label(result, text="Mano de obra imputada").grid(row=1, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Label(result, textvariable=self.var_labor_prod).grid(row=1, column=1, sticky="w", pady=3)
        ttk.Label(result, text="Coste fijo mensual (produccion)").grid(row=2, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Label(result, textvariable=self.var_total_month, style="Bold.TLabel").grid(row=2, column=1, sticky="w", pady=3)
        ttk.Label(result, text="Tarifa fija por hora").grid(row=3, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Label(result, textvariable=self.var_hour_rate).grid(row=3, column=1, sticky="w", pady=3)
        ttk.Label(result, text="Coste fijo recomendado / tanda").grid(row=4, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Label(result, textvariable=self.var_batch_cost, style="Bold.TLabel").grid(row=4, column=1, sticky="w", pady=3)
        ttk.Label(result, text="Coste fijo recomendado / ud").grid(row=5, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Label(result, textvariable=self.var_unit_cost).grid(row=5, column=1, sticky="w", pady=3)
        ttk.Label(result, text="Coste fijo actual del producto").grid(row=6, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Label(result, textvariable=self.var_current_batch).grid(row=6, column=1, sticky="w", pady=3)

        ttk.Label(
            frame,
            text="Tip: bolsitas/decoracion por unidad mejor como ingrediente (unidad=ud).",
            style="Hint.TLabel",
            wraplength=540,
            justify="left",
        ).grid(row=3, column=0, sticky="w", pady=(10, 0))
        ttk.Label(frame, textvariable=self.var_note, style="Hint.TLabel", wraplength=540, justify="left").grid(
            row=4, column=0, sticky="w", pady=(4, 0)
        )

        btns = ttk.Frame(frame)
        btns.grid(row=5, column=0, sticky="e", pady=(12, 0))
        ttk.Button(btns, text="Cancelar", command=self._cancel).grid(row=0, column=0, padx=4)
        ttk.Button(btns, text="Aplicar al producto", style="Accent.TButton", command=self._ok).grid(
            row=0, column=1, padx=(4, 0)
        )

        for v in (
            self.var_structure,
            self.var_supplies,
            self.var_supplies_pct,
            self.var_labor,
            self.var_labor_pct,
            self.var_hours_month,
            self.var_hours_batch,
            self.var_extra_batch,
            self.var_yield_units,
        ):
            v.trace_add("write", self._on_change)

        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self._cancel())

        self.update_idletasks()
        try:
            x = master.winfo_rootx() + 60
            y = master.winfo_rooty() + 60
            self.geometry(f"+{x}+{y}")
        except Exception:
            pass

        self._recalculate_preview()

    def _parse_non_negative(self, raw: str, field_name: str, allow_empty: bool = False) -> Optional[float]:
        raw = (raw or "").strip()
        if raw == "":
            if allow_empty:
                return None
            raise ValueError(f"{field_name}: vacio")
        value = parse_float(raw, field_name)
        if value < 0:
            raise ValueError(f"{field_name}: no puede ser negativo")
        return value

    def _compute(self, strict: bool) -> Optional[Dict[str, float]]:
        try:
            structure = self._parse_non_negative(self.var_structure.get(), "Estructura fija")
            supplies = self._parse_non_negative(self.var_supplies.get(), "Suministros")
            supplies_pct = self._parse_non_negative(self.var_supplies_pct.get(), "% suministros")
            labor = self._parse_non_negative(self.var_labor.get(), "Mano de obra")
            labor_pct = self._parse_non_negative(self.var_labor_pct.get(), "% mano de obra")
            hours_month = self._parse_non_negative(self.var_hours_month.get(), "Horas/mes")
            hours_batch = self._parse_non_negative(self.var_hours_batch.get(), "Horas/tanda")
            extra_batch = self._parse_non_negative(self.var_extra_batch.get(), "Extra fijo de la tanda")
            yield_units = self._parse_non_negative(self.var_yield_units.get(), "Uds/tanda", allow_empty=True)
        except ValueError:
            if strict:
                raise
            return None

        if supplies_pct is None or labor_pct is None or hours_month is None or hours_batch is None or extra_batch is None:
            return None
        if not (0 <= supplies_pct <= 100):
            raise ValueError("% suministros: debe estar entre 0 y 100")
        if not (0 <= labor_pct <= 100):
            raise ValueError("% mano de obra: debe estar entre 0 y 100")
        if hours_month <= 0:
            raise ValueError("Horas/mes: debe ser > 0")
        if hours_batch <= 0:
            raise ValueError("Horas/tanda: debe ser > 0")
        if yield_units is not None and yield_units <= 0:
            raise ValueError("Uds/tanda: debe ser > 0")

        supplies_prod = float(supplies) * (float(supplies_pct) / 100.0)
        labor_prod = float(labor) * (float(labor_pct) / 100.0)
        total_month = float(structure) + supplies_prod + labor_prod
        hour_rate = safe_div(total_month, float(hours_month))
        batch_cost_base = hour_rate * float(hours_batch)
        batch_cost = batch_cost_base + float(extra_batch)
        unit_cost = (safe_div(batch_cost, float(yield_units)) if yield_units is not None else None)

        return {
            "supplies_prod": supplies_prod,
            "labor_prod": labor_prod,
            "total_month": total_month,
            "hour_rate": hour_rate,
            "batch_cost_base": batch_cost_base,
            "extra_batch": float(extra_batch),
            "batch_cost": batch_cost,
            "unit_cost": unit_cost if unit_cost is not None else -1.0,
            "has_unit_cost": 1.0 if unit_cost is not None else 0.0,
        }

    def _recalculate_preview(self) -> None:
        try:
            data = self._compute(strict=False)
            if data is None:
                self.var_supplies_prod.set("\u2014")
                self.var_labor_prod.set("\u2014")
                self.var_total_month.set("\u2014")
                self.var_hour_rate.set("\u2014")
                self.var_batch_cost.set("\u2014")
                self.var_unit_cost.set("\u2014")
                self.var_note.set("Rellena todos los campos numericos para calcular.")
                return

            self.var_supplies_prod.set(fmt_euro(float(data["supplies_prod"])))
            self.var_labor_prod.set(fmt_euro(float(data["labor_prod"])))
            self.var_total_month.set(fmt_euro(float(data["total_month"])))
            self.var_hour_rate.set(f"{fmt_money(float(data['hour_rate']))} \u20ac/h")
            self.var_batch_cost.set(fmt_euro(float(data["batch_cost"])))
            if float(data["has_unit_cost"]) > 0:
                self.var_unit_cost.set(fmt_euro(float(data["unit_cost"])))
            else:
                self.var_unit_cost.set("\u2014")
            self.var_note.set(
                "Formula: (fijo mensual imputado / horas mes * horas tanda) + extra fijo de esta tanda."
            )
        except Exception as e:
            self.var_supplies_prod.set("\u2014")
            self.var_labor_prod.set("\u2014")
            self.var_total_month.set("\u2014")
            self.var_hour_rate.set("\u2014")
            self.var_batch_cost.set("\u2014")
            self.var_unit_cost.set("\u2014")
            self.var_note.set(str(e))

    def _on_change(self, *_args: Any) -> None:
        self._recalculate_preview()

    def _ok(self) -> None:
        try:
            data = self._compute(strict=True)
            if data is None:
                messagebox.showerror(APP_NAME, "No se pudo calcular el coste fijo por tanda.")
                return
            self.result = float(data["batch_cost"])
            self.destroy()
        except ValueError as e:
            messagebox.showerror(APP_NAME, str(e))

    def _cancel(self) -> None:
        self.result = None
        self.destroy()


class DuplicateDialog(tk.Toplevel):
    """Di\u00e1logo para pedir el nombre del producto duplicado."""

    def __init__(self, master, default_name: str):
        super().__init__(master)
        self.title("Duplicar producto")
        self.resizable(False, False)
        self.grab_set()
        self.result: Optional[str] = None

        self.var_name = tk.StringVar(value=default_name)

        frame = ttk.Frame(self, padding=14)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)

        ttk.Label(frame, text="Nombre para el nuevo producto:").grid(
            row=0, column=0, sticky="w", pady=(0, 6)
        )
        entry = ttk.Entry(frame, textvariable=self.var_name, width=45)
        entry.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        entry.select_range(0, "end")
        entry.focus_set()

        btns = ttk.Frame(frame)
        btns.grid(row=2, column=0, sticky="e", pady=(8, 0))
        ttk.Button(btns, text="Cancelar", command=self._cancel).grid(row=0, column=0, padx=4)
        ttk.Button(btns, text="\U0001f501 Duplicar", style="Accent.TButton", command=self._ok).grid(
            row=0, column=1, padx=(4, 0)
        )

        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self._cancel())

        self.update_idletasks()
        try:
            x = master.winfo_rootx() + 80
            y = master.winfo_rooty() + 80
            self.geometry(f"+{x}+{y}")
        except Exception:
            pass

    def _ok(self) -> None:
        name = self.var_name.get().strip()
        if not name:
            messagebox.showerror(APP_NAME, "El nombre no puede estar vac\u00edo.")
            return
        self.result = name
        self.destroy()

    def _cancel(self) -> None:
        self.result = None
        self.destroy()


# ---------------------------------------------------------------------------
# Pestana: Productos
# ---------------------------------------------------------------------------

class ProductsTab(ttk.Frame):
    def __init__(self, master: ttk.Notebook, db: DB, on_change, set_status):
        super().__init__(master)
        self.db = db
        self.on_change = on_change
        self.set_status = set_status
        self.current_id: Optional[int] = None
        self.search_var = tk.StringVar()
        self._all_rows: List[sqlite3.Row] = []

        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(0, weight=1)

        # --- Card izquierda: Listado de productos ---
        left_card = ttk.LabelFrame(self, text=" Listado de productos ", style="Card.TLabelframe")
        left_card.grid(row=0, column=0, sticky="nsew", padx=(12, 6), pady=12)
        left_card.columnconfigure(0, weight=1)
        left_card.rowconfigure(1, weight=1)

        search_prod_frame = ttk.Frame(left_card)
        search_prod_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        search_prod_frame.columnconfigure(1, weight=1)
        ttk.Label(search_prod_frame, text="Buscar").grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.search_entry = ttk.Entry(search_prod_frame, textvariable=self.search_var)
        self.search_entry.grid(row=0, column=1, sticky="ew")
        self.search_info_var = tk.StringVar(value="")
        ttk.Label(search_prod_frame, textvariable=self.search_info_var, style="Hint.TLabel").grid(
            row=0, column=2, sticky="e", padx=(8, 0)
        )

        cols = ("name", "yield_units")
        self.tree = ttk.Treeview(left_card, columns=cols, show="headings", height=18)
        self.tree.heading("name", text="Producto")
        self.tree.heading("yield_units", text="Uds/tanda")
        self.tree.column("name", width=200, minwidth=120)
        self.tree.column("yield_units", width=90, anchor="e", minwidth=60)
        self.tree.grid(row=1, column=0, sticky="nsew")
        setup_tree_tags(self.tree)

        sb = ttk.Scrollbar(left_card, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.grid(row=1, column=1, sticky="ns")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.search_var.trace_add("write", self._on_search_changed)

        # --- Card derecha: Detalle del producto ---
        right_card = ttk.LabelFrame(self, text=" Detalle del producto ", style="Card.TLabelframe")
        right_card.grid(row=0, column=1, sticky="nsew", padx=(6, 12), pady=12)
        right_card.columnconfigure(1, weight=1)
        right_card.rowconfigure(9, weight=1)

        self.name_var = tk.StringVar()
        self.yield_units_var = tk.StringVar(value="1")
        self.unit_weight_var = tk.StringVar()
        self.fixed_cost_var = tk.StringVar(value="0")

        r = 0
        ttk.Label(right_card, text="Nombre").grid(row=r, column=0, sticky="w", pady=6, padx=(0, 8))
        ttk.Entry(right_card, textvariable=self.name_var).grid(row=r, column=1, sticky="ew", pady=6)

        r += 1
        ttk.Label(right_card, text="Uds que salen (tanda)").grid(row=r, column=0, sticky="w", pady=6, padx=(0, 8))
        ttk.Entry(right_card, textvariable=self.yield_units_var, width=12).grid(row=r, column=1, sticky="w", pady=6)

        r += 1
        ttk.Label(right_card, text="Peso/ud (opcional, g)").grid(row=r, column=0, sticky="w", pady=6, padx=(0, 8))
        ttk.Entry(right_card, textvariable=self.unit_weight_var, width=12).grid(row=r, column=1, sticky="w", pady=6)

        r += 1
        ttk.Label(right_card, text="Notas (opcional)").grid(row=r, column=0, sticky="w", pady=6, padx=(0, 8))
        self.notes_text = tk.Text(right_card, height=3, wrap="word")
        self.notes_text.grid(row=r, column=1, sticky="ew", pady=6)

        r += 1
        ttk.Label(right_card, text="Coste fijo/tanda (\u20ac)").grid(row=r, column=0, sticky="w", pady=6, padx=(0, 8))
        fixed_row = ttk.Frame(right_card)
        fixed_row.grid(row=r, column=1, sticky="w", pady=6)
        ttk.Entry(fixed_row, textvariable=self.fixed_cost_var, width=12).grid(row=0, column=0)
        ttk.Button(fixed_row, text="Calcular", command=self.open_fixed_cost_calculator).grid(row=0, column=1, padx=(6, 0))
        ttk.Button(fixed_row, text="Globales", command=self.configure_global_fixed_defaults).grid(row=0, column=2, padx=(6, 0))

        r += 1
        ttk.Label(
            right_card,
            text="Tip: bolsitas/decoracion por unidad metelo como ingrediente (unidad=ud), no como coste fijo.",
            style="Hint.TLabel",
            wraplength=420,
            justify="left",
        ).grid(row=r, column=0, columnspan=2, sticky="w", pady=(0, 6))

        # Botones producto
        r += 1
        btns = ttk.Frame(right_card)
        btns.grid(row=r, column=0, columnspan=2, sticky="ew", pady=(12, 6))
        ttk.Button(btns, text="\u2795 Nuevo", command=self.new_product).grid(row=0, column=0, padx=(0, 4))
        ttk.Button(btns, text="\U0001f4be Guardar", style="Accent.TButton", command=self.save_product).grid(row=0, column=1, padx=4)
        ttk.Button(btns, text="\U0001f501 Duplicar", command=self.duplicate_product).grid(row=0, column=2, padx=4)
        ttk.Button(btns, text="\U0001f5d1 Borrar", command=self.delete_product).grid(row=0, column=3, padx=4)

        # Separador visual + subtitulo receta
        r += 1
        ttk.Separator(right_card, orient="horizontal").grid(row=r, column=0, columnspan=3, sticky="ew", pady=(10, 4))

        r += 1
        ttk.Label(right_card, text="Receta (ingredientes)", style="Subheader.TLabel").grid(
            row=r, column=0, columnspan=2, sticky="w", pady=(4, 6)
        )

        # Treeview receta
        r += 1
        recipe_frame = ttk.Frame(right_card)
        recipe_frame.grid(row=r, column=0, columnspan=3, sticky="nsew")
        recipe_frame.columnconfigure(0, weight=1)
        recipe_frame.rowconfigure(0, weight=1)

        cols2 = ("ingredient", "qty", "unit", "unit_cost", "line_cost")
        self.recipe = ttk.Treeview(recipe_frame, columns=cols2, show="headings", height=10)
        self.recipe.heading("ingredient", text="Ingrediente")
        self.recipe.heading("qty", text="Cantidad")
        self.recipe.heading("unit", text="Unidad")
        self.recipe.heading("unit_cost", text="\u20ac/unidad")
        self.recipe.heading("line_cost", text="Coste")
        self.recipe.column("ingredient", width=200, minwidth=120)
        self.recipe.column("qty", width=80, anchor="e", minwidth=60)
        self.recipe.column("unit", width=55, anchor="center", minwidth=40)
        self.recipe.column("unit_cost", width=85, anchor="e", minwidth=60)
        self.recipe.column("line_cost", width=85, anchor="e", minwidth=60)
        self.recipe.grid(row=0, column=0, sticky="nsew")
        setup_tree_tags(self.recipe)
        self.recipe.bind("<Double-1>", self._on_recipe_activate)
        self.recipe.bind("<Return>", self._on_recipe_activate)
        self.recipe.bind("<Delete>", self._on_recipe_delete)

        sb2 = ttk.Scrollbar(recipe_frame, orient="vertical", command=self.recipe.yview)
        self.recipe.configure(yscrollcommand=sb2.set)
        sb2.grid(row=0, column=1, sticky="ns")

        # Botones receta
        r += 1
        btns2 = ttk.Frame(right_card)
        btns2.grid(row=r, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Button(btns2, text="\u2795 A\u00f1adir ingrediente", command=self.add_line).grid(row=0, column=0, padx=(0, 4))
        ttk.Button(btns2, text="\u270e Editar cantidad", command=self.edit_line).grid(row=0, column=1, padx=4)
        ttk.Button(btns2, text="\u2715 Quitar", command=self.remove_line).grid(row=0, column=2, padx=4)

        self.refresh()

    def _on_search_changed(self, *_args: Any) -> None:
        self.refresh()

    def _on_recipe_activate(self, event=None):
        self.edit_line()
        return "break"

    def _on_recipe_delete(self, event=None):
        self.remove_line()
        return "break"

    def refresh(self) -> None:
        selected_id = str(self.current_id) if self.current_id is not None else None
        self._all_rows = self.db.list_products()
        q = normalize_search_text(self.search_var.get())
        if q:
            rows = [r for r in self._all_rows if q in normalize_search_text(str(r["name"]))]
            self.search_info_var.set(f"{len(rows)} / {len(self._all_rows)}")
        else:
            rows = self._all_rows
            self.search_info_var.set(f"{len(rows)}")

        for i in self.tree.get_children():
            self.tree.delete(i)
        for r in rows:
            self.tree.insert("", "end", iid=str(r["id"]),
                             values=(r["name"], fmt_money(float(r["yield_units"]))))
        apply_stripes(self.tree)

        if selected_id and self.tree.exists(selected_id):
            self.tree.selection_set(selected_id)
            self.tree.focus(selected_id)
            self.tree.see(selected_id)
            self._on_select()
        elif self.current_id is not None:
            self._refresh_recipe()

    def _on_select(self, event=None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        product_id = int(sel[0])
        row = self.db.get_product(product_id)
        if row is None:
            return
        self.current_id = product_id
        self.name_var.set(row["name"])
        self.yield_units_var.set(fmt_money(float(row["yield_units"])))
        self.unit_weight_var.set("" if row["unit_weight"] is None else fmt_money(float(row["unit_weight"])))
        self.notes_text.delete("1.0", "end")
        self.notes_text.insert("1.0", "" if row["notes"] is None else str(row["notes"]))
        self.fixed_cost_var.set(fmt_money(float(row["fixed_cost_per_batch"])) if row["fixed_cost_per_batch"] is not None else "0")
        self._refresh_recipe()

    def _refresh_recipe(self) -> None:
        for i in self.recipe.get_children():
            self.recipe.delete(i)
        if self.current_id is None:
            return
        lines = self.db.list_product_lines(self.current_id)
        for r in lines:
            pack_qty = float(r["pack_qty"])
            pack_price = float(r["pack_price"])
            unit_cost = safe_div(pack_price, pack_qty)
            qty = float(r["qty"])
            line_cost = qty * unit_cost
            self.recipe.insert(
                "", "end",
                iid=str(r["ingredient_id"]),
                values=(
                    r["ingredient_name"],
                    fmt_money(qty),
                    r["unit"],
                    f"{fmt_money(unit_cost)} \u20ac",
                    f"{fmt_money(line_cost)} \u20ac",
                ),
            )
        apply_stripes(self.recipe)

    def new_product(self) -> None:
        self.current_id = None
        self.tree.selection_remove(self.tree.selection())
        self.name_var.set("")
        self.yield_units_var.set("1")
        self.unit_weight_var.set("")
        self.notes_text.delete("1.0", "end")
        self.fixed_cost_var.set("0")
        for i in self.recipe.get_children():
            self.recipe.delete(i)

    def duplicate_product(self) -> None:
        if self.current_id is None:
            self.set_status("\u2139 Selecciona un producto para duplicarlo")
            return

        source = self.db.get_product(self.current_id)
        if source is None:
            messagebox.showerror(APP_NAME, "Producto no encontrado.")
            return

        default_name = f"{source['name']} (copia)"
        dlg = DuplicateDialog(self, default_name)
        self.wait_window(dlg)
        if dlg.result is None:
            return
        new_name = dlg.result

        try:
            new_id = self.db.clone_product(self.current_id, new_name)
            self.current_id = new_id
            self.on_change()
            self.tree.selection_set(str(new_id))
            self.tree.focus(str(new_id))
            self.tree.see(str(new_id))
            self._on_select()
            self.set_status("\u2713 Producto duplicado correctamente")
        except ValueError as e:
            messagebox.showerror(APP_NAME, str(e))
            self.set_status(f"\u2717 {e}")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error al duplicar: {e}")

    def configure_global_fixed_defaults(self) -> None:
        defaults = self.db.get_global_fixed_defaults()
        dlg = GlobalFixedDefaultsDialog(self, defaults)
        self.wait_window(dlg)
        if dlg.result is None:
            return
        try:
            self.db.set_global_fixed_defaults(
                structure_month=float(dlg.result["structure_month"]),
                supplies_month=float(dlg.result["supplies_month"]),
                supplies_pct=float(dlg.result["supplies_pct"]),
                labor_month=float(dlg.result["labor_month"]),
                labor_pct=float(dlg.result["labor_pct"]),
            )
            monthly_total = (
                float(dlg.result["structure_month"])
                + float(dlg.result["supplies_month"]) * float(dlg.result["supplies_pct"]) / 100.0
                + float(dlg.result["labor_month"]) * float(dlg.result["labor_pct"]) / 100.0
            )
            self.set_status(f"\u2713 Globales guardados (imputado: {fmt_euro(monthly_total)}/mes)")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error al guardar globales: {e}")

    def open_fixed_cost_calculator(self) -> None:
        try:
            current_fixed = parse_float(self.fixed_cost_var.get(), "Coste fijo/tanda")
        except ValueError:
            current_fixed = 0.0
        try:
            current_yield = parse_float(self.yield_units_var.get(), "Uds que salen")
            if current_yield <= 0:
                current_yield = None
        except ValueError:
            current_yield = None

        defaults = self.db.get_global_fixed_defaults()
        dlg = FixedCostDialog(
            self,
            initial_batch_cost=current_fixed,
            initial_yield_units=current_yield,
            global_defaults=defaults,
        )
        self.wait_window(dlg)
        if dlg.result is None:
            return

        self.fixed_cost_var.set(fmt_money(dlg.result))
        if current_yield is not None and current_yield > 0:
            per_unit = safe_div(float(dlg.result), float(current_yield))
            self.set_status(
                f"\u2713 Coste fijo aplicado: {fmt_euro(float(dlg.result))}/tanda ({fmt_euro(per_unit)}/ud)"
            )
        else:
            self.set_status(f"\u2713 Coste fijo aplicado: {fmt_euro(float(dlg.result))}/tanda")

    def save_product(self) -> None:
        try:
            name = self.name_var.get()
            yield_units = parse_float(self.yield_units_var.get(), "Unidades que salen")
            unit_weight_txt = self.unit_weight_var.get().strip()
            unit_weight = None if unit_weight_txt == "" else parse_float(unit_weight_txt, "Peso por unidad")
            notes = self.notes_text.get("1.0", "end").strip()
            fixed_cost = parse_float(self.fixed_cost_var.get(), "Coste fijo por tanda")
            if fixed_cost < 0:
                raise ValueError("El coste fijo por tanda no puede ser negativo")

            new_id = self.db.save_product(self.current_id, name, yield_units, unit_weight, notes, fixed_cost)
            self.current_id = new_id
            self.refresh()
            self.tree.selection_set(str(new_id))
            self.on_change()
            self.set_status("\u2713 Producto guardado correctamente")
        except sqlite3.IntegrityError:
            messagebox.showerror(APP_NAME, "Ya existe un producto con ese nombre.")
            self.set_status("\u2717 Error: nombre duplicado")
        except ValueError as e:
            messagebox.showerror(APP_NAME, str(e))
            self.set_status(f"\u2717 {e}")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error al guardar: {e}")

    def delete_product(self) -> None:
        if self.current_id is None:
            self.set_status("\u2139 Selecciona un producto para borrarlo")
            return
        row = self.db.get_product(self.current_id)
        prod_name = str(row["name"]) if row is not None else "(desconocido)"
        if not messagebox.askyesno(APP_NAME, f"\u00bfBorrar producto \"{prod_name}\" y toda su receta?"):
            return
        try:
            self.db.delete_product(self.current_id)
            self.new_product()
            self.refresh()
            self.on_change()
            self.set_status("\u2713 Producto eliminado")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error al borrar: {e}")

    def _ingredient_choices(self) -> List[Tuple[int, str, str]]:
        rows = self.db.list_ingredients()
        return [(int(r["id"]), str(r["name"]), str(r["unit"])) for r in rows]

    def add_line(self) -> None:
        if self.current_id is None:
            self.set_status("\u2139 Primero crea/guarda el producto (nombre y unidades)")
            return
        choices = self._ingredient_choices()
        if not choices:
            self.set_status("\u2139 Primero crea ingredientes en la pesta\u00f1a Ingredientes")
            return

        dlg = ProductLineDialog(self, "A\u00f1adir ingrediente a la receta", choices)
        self.wait_window(dlg)
        if dlg.result is None:
            return
        ing_id, qty = dlg.result
        try:
            self.db.upsert_product_line(self.current_id, ing_id, qty)
            self._refresh_recipe()
            self.on_change()
            self.set_status("\u2713 Ingrediente a\u00f1adido a la receta")
        except ValueError as e:
            messagebox.showerror(APP_NAME, str(e))
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error: {e}")

    def edit_line(self) -> None:
        if self.current_id is None:
            self.set_status("\u2139 Selecciona un producto")
            return
        sel = self.recipe.selection()
        if not sel:
            self.set_status("\u2139 Selecciona una linea de la receta")
            return
        ing_id = int(sel[0])
        lines = {int(r["ingredient_id"]): float(r["qty"]) for r in self.db.list_product_lines(self.current_id)}
        qty0 = lines.get(ing_id, None)
        choices = self._ingredient_choices()
        dlg = ProductLineDialog(self, "Editar cantidad", choices, initial_ingredient_id=ing_id, initial_qty=qty0)
        self.wait_window(dlg)
        if dlg.result is None:
            return
        ing_id2, qty = dlg.result
        try:
            self.db.upsert_product_line(self.current_id, ing_id2, qty)
            self._refresh_recipe()
            self.on_change()
            self.set_status("\u2713 Cantidad actualizada")
        except ValueError as e:
            messagebox.showerror(APP_NAME, str(e))
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error: {e}")

    def remove_line(self) -> None:
        if self.current_id is None:
            self.set_status("\u2139 Selecciona un producto")
            return
        sel = self.recipe.selection()
        if not sel:
            self.set_status("\u2139 Selecciona una linea de la receta")
            return
        ing_id = int(sel[0])
        values = self.recipe.item(sel[0], "values")
        ing_name = values[0] if values else str(ing_id)
        if not messagebox.askyesno(APP_NAME, f"\u00bfQuitar \"{ing_name}\" de la receta?"):
            return
        try:
            self.db.delete_product_line_by_ingredient(self.current_id, ing_id)
            self._refresh_recipe()
            self.on_change()
            self.set_status("\u2713 Ingrediente quitado de la receta")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error: {e}")


# ---------------------------------------------------------------------------
# Pestana: Calculadora de escandallo
# ---------------------------------------------------------------------------

class CalculatorTab(ttk.Frame):
    def __init__(self, master: ttk.Notebook, db: DB, set_status):
        super().__init__(master)
        self.db = db
        self.set_status = set_status
        self.current_product_id: Optional[int] = None
        self.product_search_var = tk.StringVar()
        self.search_info_var = tk.StringVar(value="")
        self.all_products: List[sqlite3.Row] = []
        self.current_suggested_pvp: Optional[float] = None

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # --- Card: Resumen ---
        summary_card = ttk.LabelFrame(self, text=" Resumen ", style="Card.TLabelframe")
        summary_card.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 6))
        summary_card.columnconfigure(1, weight=1)

        # Buscador + selector de producto
        ttk.Label(summary_card, text="Buscar producto").grid(row=0, column=0, sticky="w", pady=6, padx=(0, 8))
        search_entry = ttk.Entry(summary_card, textvariable=self.product_search_var)
        search_entry.grid(row=0, column=1, sticky="ew", pady=6)
        ttk.Label(summary_card, textvariable=self.search_info_var, style="Hint.TLabel").grid(
            row=0, column=2, sticky="e", pady=6
        )
        self.product_search_var.trace_add("write", self._on_product_search_changed)

        ttk.Label(summary_card, text="Producto").grid(row=1, column=0, sticky="w", pady=6, padx=(0, 8))
        self.product_var = tk.StringVar()
        self.cb = ttk.Combobox(summary_card, textvariable=self.product_var, state="readonly")
        self.cb.grid(row=1, column=1, sticky="ew", pady=6)
        self.cb.bind("<<ComboboxSelected>>", self._on_product_selected)
        ttk.Button(summary_card, text="\U0001f504 Recalcular", style="Accent.TButton",
                   command=self.recalculate).grid(row=1, column=2, padx=(8, 0), pady=6)

        # Separador
        ttk.Separator(summary_card, orient="horizontal").grid(row=2, column=0, columnspan=3, sticky="ew", pady=6)

        # Variables de estado
        self.total_cost_var = tk.StringVar(value="\u2014")
        self.cost_per_unit_var = tk.StringVar(value="\u2014")
        self.yield_units_var = tk.StringVar(value="\u2014")
        self.margin_pct_var = tk.StringVar(value="0")
        self.suggested_pvp_var = tk.StringVar(value="\u2014")
        self.batch_weight_var = tk.StringVar(value="\u2014")
        self.cost_per_100g_var = tk.StringVar(value="\u2014")
        self.cost_per_kg_var = tk.StringVar(value="\u2014")
        self.pvp_manual_var = tk.StringVar(value="")
        self.real_margin_var = tk.StringVar(value="\u2014")
        self.price_mode_var = tk.StringVar(value="\u2014")

        # --- Seccion: Costes de produccion ---
        totals = ttk.Frame(summary_card)
        totals.grid(row=3, column=0, columnspan=3, sticky="ew")

        ttk.Label(totals, text="Uds/tanda:").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Label(totals, textvariable=self.yield_units_var, style="Bold.TLabel").grid(row=0, column=1, sticky="w", padx=(4, 20))
        ttk.Label(totals, text="Coste total tanda:").grid(row=0, column=2, sticky="w", pady=4)
        ttk.Label(totals, textvariable=self.total_cost_var, style="Bold.TLabel").grid(row=0, column=3, sticky="w", padx=(4, 20))
        ttk.Label(totals, text="Coste/unidad:").grid(row=0, column=4, sticky="w", pady=4)
        ttk.Label(totals, textvariable=self.cost_per_unit_var, style="Bold.TLabel").grid(row=0, column=5, sticky="w")

        # Metricas de peso (se rellenan si el producto tiene peso/ud definido)
        ttk.Label(totals, text="Peso total tanda:").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Label(totals, textvariable=self.batch_weight_var, style="Bold.TLabel").grid(row=1, column=1, sticky="w", padx=(4, 20))
        ttk.Label(totals, text="Coste/100 g:").grid(row=1, column=2, sticky="w", pady=4)
        ttk.Label(totals, textvariable=self.cost_per_100g_var, style="Bold.TLabel").grid(row=1, column=3, sticky="w", padx=(4, 20))
        ttk.Label(totals, text="Coste/kg:").grid(row=1, column=4, sticky="w", pady=4)
        ttk.Label(totals, textvariable=self.cost_per_kg_var, style="Bold.TLabel").grid(row=1, column=5, sticky="w")

        # --- Separador visual ---
        ttk.Separator(totals, orient="horizontal").grid(row=2, column=0, columnspan=6, sticky="ew", pady=8)
        ttk.Label(totals, text="Precios y m\u00e1rgenes", style="Subheader.TLabel").grid(row=3, column=0, columnspan=6, sticky="w", pady=(0, 4))

        # Margen deseado y PVP sugerido
        ttk.Label(totals, text="Margen deseado (%):").grid(row=4, column=0, sticky="w", pady=4)
        margin_entry = ttk.Entry(totals, textvariable=self.margin_pct_var, width=8)
        margin_entry.grid(row=4, column=1, sticky="w", pady=4)
        margin_entry.bind("<Return>", lambda e: self.recalculate())
        margin_entry.bind("<FocusOut>", lambda e: self.recalculate())
        ttk.Label(totals, text="PVP sugerido (auto):").grid(row=4, column=2, sticky="w", pady=4)
        ttk.Label(totals, textvariable=self.suggested_pvp_var, style="Bold.TLabel").grid(row=4, column=3, sticky="w", pady=4)
        ttk.Label(
            totals,
            text="Se calcula con coste/unidad + margen deseado",
            style="Hint.TLabel",
        ).grid(row=4, column=4, columnspan=2, sticky="w", padx=(8, 0), pady=4)

        # PVP real y margen real
        ttk.Label(totals, text="PVP real (venta, \u20ac):").grid(row=5, column=0, sticky="w", pady=4)
        pvp_frame = ttk.Frame(totals)
        pvp_frame.grid(row=5, column=1, columnspan=3, sticky="w", pady=4)
        ttk.Entry(pvp_frame, textvariable=self.pvp_manual_var, width=10).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(pvp_frame, text="\U0001f4be Guardar PVP real", command=self.save_pvp_manual).grid(row=0, column=1)
        ttk.Button(pvp_frame, text="\u21a9 Usar sugerido", command=self.use_suggested_pvp).grid(row=0, column=2, padx=(6, 0))
        ttk.Label(totals, text="Margen con PVP real:").grid(row=5, column=4, sticky="w", pady=4)
        ttk.Label(totals, textvariable=self.real_margin_var, style="Bold.TLabel").grid(row=5, column=5, sticky="w", pady=4)

        ttk.Label(
            totals,
            text="Si guardas PVP real, manda sobre el sugerido para analizar margen real.",
            style="Hint.TLabel",
        ).grid(row=6, column=0, columnspan=6, sticky="w", pady=(2, 2))
        ttk.Label(totals, text="Modo actual de precio:").grid(row=7, column=0, sticky="w", pady=2)
        ttk.Label(totals, textvariable=self.price_mode_var, style="Bold.TLabel").grid(row=7, column=1, columnspan=5, sticky="w", pady=2)

        # --- Card: Desglose ---
        breakdown_card = ttk.LabelFrame(self, text=" Desglose de costes ", style="Card.TLabelframe")
        breakdown_card.grid(row=2, column=0, sticky="nsew", padx=12, pady=6)
        breakdown_card.columnconfigure(0, weight=1)
        breakdown_card.rowconfigure(0, weight=1)

        cols = ("ingredient", "qty", "unit", "unit_cost", "line_cost")
        self.tree = ttk.Treeview(breakdown_card, columns=cols, show="headings", height=12)
        self.tree.heading("ingredient", text="Ingrediente")
        self.tree.heading("qty", text="Cantidad")
        self.tree.heading("unit", text="Unidad")
        self.tree.heading("unit_cost", text="\u20ac/unidad")
        self.tree.heading("line_cost", text="Coste")
        self.tree.column("ingredient", width=240, minwidth=140)
        self.tree.column("qty", width=90, anchor="e", minwidth=60)
        self.tree.column("unit", width=65, anchor="center", minwidth=45)
        self.tree.column("unit_cost", width=95, anchor="e", minwidth=70)
        self.tree.column("line_cost", width=95, anchor="e", minwidth=70)
        self.tree.grid(row=0, column=0, sticky="nsew")
        setup_tree_tags(self.tree)

        # Scrollbars vertical + horizontal
        ysb = ttk.Scrollbar(breakdown_card, orient="vertical", command=self.tree.yview)
        ysb.grid(row=0, column=1, sticky="ns")
        xsb = ttk.Scrollbar(breakdown_card, orient="horizontal", command=self.tree.xview)
        xsb.grid(row=1, column=0, sticky="ew")
        self.tree.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)

        # Botones de accion
        btns = ttk.Frame(self)
        btns.grid(row=3, column=0, sticky="w", padx=12, pady=6)
        ttk.Button(btns, text="\U0001f4be Guardar en hist\u00f3rico", style="Accent.TButton",
                   command=self.save_history).grid(row=0, column=0, padx=(0, 4))
        ttk.Button(btns, text="\U0001f4e4 Exportar CSV", command=self.export_csv).grid(row=0, column=1, padx=4)

        # --- Card: Historico ---
        hist_card = ttk.LabelFrame(self, text=" Hist\u00f3rico (\u00faltimos 4 c\u00e1lculos guardados) ", style="Card.TLabelframe")
        hist_card.grid(row=4, column=0, sticky="ew", padx=12, pady=(6, 12))
        hist_card.columnconfigure(0, weight=1)

        cols2 = ("created_at", "total_cost", "cost_per_unit")
        self.hist = ttk.Treeview(hist_card, columns=cols2, show="headings", height=4)
        self.hist.heading("created_at", text="Fecha")
        self.hist.heading("total_cost", text="Total")
        self.hist.heading("cost_per_unit", text="Coste/unidad")
        self.hist.column("created_at", width=150, minwidth=120)
        self.hist.column("total_cost", width=100, anchor="e", minwidth=80)
        self.hist.column("cost_per_unit", width=100, anchor="e", minwidth=80)
        self.hist.grid(row=0, column=0, sticky="ew")
        setup_tree_tags(self.hist)

        sb_hist = ttk.Scrollbar(hist_card, orient="vertical", command=self.hist.yview)
        self.hist.configure(yscrollcommand=sb_hist.set)
        sb_hist.grid(row=0, column=1, sticky="ns")

        self.refresh_products()

    def refresh_products(self) -> None:
        self.all_products = self.db.list_products()
        q = normalize_search_text(self.product_search_var.get())
        if q:
            products = [p for p in self.all_products if q in normalize_search_text(str(p["name"]))]
            self.search_info_var.set(f"{len(products)} / {len(self.all_products)}")
        else:
            products = self.all_products
            self.search_info_var.set(f"{len(products)}")

        display = []
        self.display_to_id: Dict[str, int] = {}
        for p in products:
            label = str(p["name"])
            display.append(label)
            self.display_to_id[label] = int(p["id"])
        self.cb["values"] = display

        selected_ok = False
        if self.current_product_id is not None:
            p = self.db.get_product(self.current_product_id)
            if p is not None:
                label = str(p["name"])
                if label in self.display_to_id:
                    self.product_var.set(label)
                    selected_ok = True

        if not selected_ok:
            if display:
                self.product_var.set(display[0])
                self.current_product_id = self.display_to_id[display[0]]
            else:
                self.product_var.set("")
                self.current_product_id = None

        self._set_current_margin_from_db()
        self._set_current_pvp_manual_from_db()
        self.recalculate()

    def _on_product_search_changed(self, *_args: Any) -> None:
        self.refresh_products()

    def _on_product_selected(self, event=None) -> None:
        name = self.product_var.get()
        self.current_product_id = self.display_to_id.get(name)
        self._set_current_margin_from_db()
        self._set_current_pvp_manual_from_db()
        self.recalculate()

    def _set_current_margin_from_db(self) -> None:
        if self.current_product_id is None:
            self.margin_pct_var.set("0")
            return
        p = self.db.get_product(self.current_product_id)
        margin_pct = 0.0
        if p is not None and p["margin_pct"] is not None:
            margin_pct = float(p["margin_pct"])
        self.margin_pct_var.set(fmt_money(margin_pct))

    def _set_current_pvp_manual_from_db(self) -> None:
        if self.current_product_id is None:
            self.pvp_manual_var.set("")
            self.real_margin_var.set("\u2014")
            self.price_mode_var.set("\u2014")
            return
        p = self.db.get_product(self.current_product_id)
        if p is not None and p["pvp_manual"] is not None:
            self.pvp_manual_var.set(fmt_money(float(p["pvp_manual"])))
            self.price_mode_var.set("Usando PVP REAL guardado")
        else:
            self.pvp_manual_var.set("")
            self.price_mode_var.set("Usando PVP SUGERIDO (sin PVP real)")
        self.real_margin_var.set("\u2014")

    def _parse_margin_pct(self) -> float:
        raw = self.margin_pct_var.get().strip()
        if raw == "":
            return 0.0
        margin_pct = parse_float(raw, "Margen %")
        if margin_pct < 0:
            raise ValueError("El margen % no puede ser negativo")
        return margin_pct

    def _parse_pvp_manual(self) -> Optional[float]:
        raw = self.pvp_manual_var.get().strip()
        if raw == "":
            return None
        pvp_manual = parse_float(raw, "PVP real (\u20ac)")
        if pvp_manual <= 0:
            raise ValueError("El PVP real debe ser > 0")
        return pvp_manual

    def recalculate(self) -> None:
        for i in self.tree.get_children():
            self.tree.delete(i)
        for i in self.hist.get_children():
            self.hist.delete(i)

        if self.current_product_id is None:
            self.yield_units_var.set("\u2014")
            self.total_cost_var.set("\u2014")
            self.cost_per_unit_var.set("\u2014")
            self.suggested_pvp_var.set("\u2014")
            self.real_margin_var.set("\u2014")
            self.batch_weight_var.set("\u2014")
            self.cost_per_100g_var.set("\u2014")
            self.cost_per_kg_var.set("\u2014")
            self.price_mode_var.set("\u2014")
            self.current_suggested_pvp = None
            return

        try:
            result = self.db.calculate_product_cost(self.current_product_id)
            margin_pct = self._parse_margin_pct()
            margin_stored = float(result.get("margin_pct", 0.0))
            if abs(margin_pct - margin_stored) > 1e-12:
                self.db.set_product_margin_pct(self.current_product_id, margin_pct)
            self.margin_pct_var.set(fmt_money(margin_pct))

            cost_per_unit = float(result["cost_per_unit"])
            suggested_pvp = cost_per_unit * (1 + margin_pct / 100.0)
            self.current_suggested_pvp = suggested_pvp

            self.yield_units_var.set(fmt_money(float(result["yield_units"])))
            self.total_cost_var.set(fmt_euro(float(result["total_cost"])))
            self.cost_per_unit_var.set(fmt_euro(cost_per_unit))
            self.suggested_pvp_var.set(fmt_euro(suggested_pvp))

            pvp_manual = self._parse_pvp_manual()
            if pvp_manual is not None:
                margin_real_pct = safe_div((pvp_manual - cost_per_unit), pvp_manual) * 100.0
                self.real_margin_var.set(f"{margin_real_pct:.1f} %")
                self.price_mode_var.set(f"Usando PVP REAL guardado: {fmt_euro(pvp_manual)}")
            else:
                self.real_margin_var.set("\u2014 (sin PVP real)")
                self.price_mode_var.set(f"Usando PVP SUGERIDO: {fmt_euro(suggested_pvp)}")

            unit_weight = result.get("unit_weight")
            if unit_weight is not None and float(unit_weight) > 0:
                batch_weight_g = float(result["yield_units"]) * float(unit_weight)
                self.batch_weight_var.set(f"{fmt_money(batch_weight_g)} g")
                self.cost_per_100g_var.set(fmt_euro(safe_div(float(result["total_cost"]) * 100.0, batch_weight_g)))
                self.cost_per_kg_var.set(fmt_euro(safe_div(float(result["total_cost"]) * 1000.0, batch_weight_g)))
            else:
                self.batch_weight_var.set("sin peso/ud")
                self.cost_per_100g_var.set("\u2014")
                self.cost_per_kg_var.set("\u2014")

            for line in result["breakdown"]:
                self.tree.insert(
                    "", "end",
                    values=(
                        line["ingredient_name"],
                        fmt_money(float(line["qty"])),
                        line["unit"],
                        f"{fmt_money(float(line['unit_cost']))} \u20ac",
                        f"{fmt_money(float(line['line_cost']))} \u20ac",
                    ),
                )
            apply_stripes(self.tree)

            hist_rows = self.db.product_cost_history(self.current_product_id, limit=4)
            for r in hist_rows:
                self.hist.insert(
                    "", "end",
                    values=(
                        str(r["created_at"])[:16],
                        fmt_euro(float(r["total_cost"])),
                        fmt_euro(float(r["cost_per_unit"])),
                    ),
                )
            apply_stripes(self.hist)
        except Exception as e:
            self.current_suggested_pvp = None
            messagebox.showerror(APP_NAME, f"Error al calcular: {e}")

    def save_pvp_manual(self) -> None:
        if self.current_product_id is None:
            self.set_status("\u2139 Selecciona un producto")
            return
        try:
            pvp_manual = self._parse_pvp_manual()
            self.db.set_product_pvp_manual(self.current_product_id, pvp_manual)
            if pvp_manual is None:
                self.set_status("\u2713 PVP real borrado: se usara el sugerido")
            else:
                self.pvp_manual_var.set(fmt_money(pvp_manual))
                self.set_status("\u2713 PVP real guardado correctamente")
            self.recalculate()
        except ValueError as e:
            messagebox.showerror(APP_NAME, str(e))
            self.set_status(f"\u2717 {e}")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error: {e}")

    def use_suggested_pvp(self) -> None:
        if self.current_product_id is None:
            self.set_status("\u2139 Selecciona un producto")
            return
        if self.current_suggested_pvp is None:
            self.recalculate()
        if self.current_suggested_pvp is None:
            self.set_status("\u2717 No se pudo calcular el PVP sugerido")
            return
        try:
            self.db.set_product_pvp_manual(self.current_product_id, self.current_suggested_pvp)
            self.pvp_manual_var.set(fmt_money(self.current_suggested_pvp))
            self.recalculate()
            self.set_status("\u2713 PVP sugerido copiado y guardado como PVP real")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error: {e}")

    def save_history(self) -> None:
        if self.current_product_id is None:
            self.set_status("\u2139 Selecciona un producto")
            return
        try:
            result = self.db.calculate_product_cost(self.current_product_id)
            self.db.save_product_cost_history(self.current_product_id, float(result["total_cost"]), float(result["cost_per_unit"]))
            self.recalculate()
            self.set_status("\u2713 C\u00e1lculo guardado en hist\u00f3rico")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error: {e}")

    def export_csv(self) -> None:
        if self.current_product_id is None:
            self.set_status("\u2139 Selecciona un producto")
            return
        try:
            result = self.db.calculate_product_cost(self.current_product_id)
        except Exception as e:
            messagebox.showerror(APP_NAME, f"No se puede calcular: {e}")
            return

        default_name = f"escandallo_{result['product_name'].replace(' ', '_')}.csv"
        initial_dir = get_data_dir()
        path = filedialog.asksaveasfilename(
            title="Guardar CSV",
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            initialdir=initial_dir,
            initialfile=default_name,
        )
        if not path:
            return

        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as f:
                # Ayuda a Excel (ES) a detectar separador ';' al abrir con doble click.
                f.write("sep=;\n")
                writer = csv.writer(f, delimiter=";", lineterminator="\n")
                writer.writerow(["Producto", "Unidades/tanda", "Coste total (\u20ac)", "Coste/unidad (\u20ac)"])
                writer.writerow(
                    [
                        result["product_name"],
                        fmt_excel_num(float(result["yield_units"])),
                        fmt_excel_num(float(result["total_cost"])),
                        fmt_excel_num(float(result["cost_per_unit"])),
                    ]
                )
                writer.writerow([])
                writer.writerow(["Ingrediente", "Cantidad", "Unidad", "\u20ac/unidad", "Coste"])
                for line in result["breakdown"]:
                    writer.writerow(
                        [
                            line["ingredient_name"],
                            fmt_excel_num(float(line["qty"])),
                            line["unit"],
                            fmt_excel_num(float(line["unit_cost"])),
                            fmt_excel_num(float(line["line_cost"])),
                        ]
                    )
            self.set_status(f"\u2713 CSV exportado: {os.path.basename(path)}")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error al exportar: {e}")


# ---------------------------------------------------------------------------
# Ventana principal
# ---------------------------------------------------------------------------

class EscandalloApp(tk.Tk):
    def __init__(self, db: DB):
        super().__init__()
        self.db = db
        self.title(APP_NAME)
        try:
            self._cookie_icon = create_cookie_icon(32)
            self.iconphoto(True, self._cookie_icon)
        except Exception:
            pass
        self.geometry("1160x800")
        self.minsize(1000, 700)

        # Estilos
        setup_styles(self)

        # Layout principal
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        # Notebook (pestanas)
        self.nb = ttk.Notebook(self)
        self.nb.grid(row=0, column=0, sticky="nsew")

        # Barra de estado
        self.status_bar = StatusBar(self)
        self.status_bar.grid(row=1, column=0, sticky="ew")

        # Pestanas
        self.ingredients_tab = IngredientsTab(self.nb, db, on_change=self.on_data_change, set_status=self.status_bar.set)
        self.products_tab = ProductsTab(self.nb, db, on_change=self.on_data_change, set_status=self.status_bar.set)
        self.calc_tab = CalculatorTab(self.nb, db, set_status=self.status_bar.set)

        self.nb.add(self.ingredients_tab, text="  Ingredientes  ")
        self.nb.add(self.products_tab, text="  Productos  ")
        self.nb.add(self.calc_tab, text="  Calcular escandallo  ")

        # Atajos globales de productividad
        self.bind_all("<Control-s>", self._on_shortcut_save, add="+")
        self.bind_all("<Control-S>", self._on_shortcut_save, add="+")
        self.bind_all("<Control-n>", self._on_shortcut_new, add="+")
        self.bind_all("<Control-N>", self._on_shortcut_new, add="+")

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def on_data_change(self) -> None:
        self.ingredients_tab.refresh()
        self.products_tab.refresh()
        self.calc_tab.refresh_products()

    def _is_modal_dialog_open(self) -> bool:
        grabbed = self.grab_current()
        if grabbed is None:
            return False
        return grabbed.winfo_toplevel() is not self

    def _active_tab_widget(self):
        tab_id = self.nb.select()
        if not tab_id:
            return None
        return self.nb.nametowidget(tab_id)

    def _on_shortcut_save(self, event=None):
        if self._is_modal_dialog_open():
            return "break"
        active = self._active_tab_widget()
        if active is self.ingredients_tab:
            self.ingredients_tab.save_ingredient()
            return "break"
        if active is self.products_tab:
            self.products_tab.save_product()
            return "break"
        if active is self.calc_tab:
            self.calc_tab.save_history()
            return "break"
        return None

    def _on_shortcut_new(self, event=None):
        if self._is_modal_dialog_open():
            return "break"
        active = self._active_tab_widget()
        if active is self.ingredients_tab:
            self.ingredients_tab.new_ingredient()
            self.status_bar.set("\u2139 Nuevo ingrediente")
            return "break"
        if active is self.products_tab:
            self.products_tab.new_product()
            self.status_bar.set("\u2139 Nuevo producto")
            return "break"
        return None

    def _on_close(self) -> None:
        try:
            self.db.close()
        finally:
            self.destroy()


def main() -> None:
    data_dir = get_data_dir()
    db_path = os.path.join(data_dir, DB_FILENAME)
    db = DB(db_path)
    app = EscandalloApp(db)
    app.mainloop()


if __name__ == "__main__":
    main()

