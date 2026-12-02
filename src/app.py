"""Epson Mürekkep Pedi Sıfırlayıcı - Tkinter GUI."""

from __future__ import annotations

import argparse
from datetime import datetime
import queue
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from pathlib import Path
from typing import Any, Optional

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import usb_runtime  # noqa: E402


INTERFACE_OPTIONS: dict[str, Optional[int]] = {
    "Otomatik (Önerilen)": None,
    "Interface 1": 1,
    "Interface 2": 2,
    "Interface 0": 0,
}

WASTE_ROWS = (
    ("main_waste", "Ana Atık Pedi (main_waste)"),
    ("borderless_waste", "Kenarlıksız Ped (borderless_waste)"),
    ("third_waste", "Üçüncü Sayaç (third_waste)"),
)


class EpsonResetApp(tk.Tk):
    """Main window for reading and resetting Epson waste ink counters."""

    def __init__(self) -> None:
        super().__init__()
        self.title("Epson Mürekkep Pedi Sıfırlayıcı")
        self.geometry("680x620")
        self.minsize(620, 560)

        self._events: queue.Queue[tuple[str, Any]] = queue.Queue()
        self._busy = False
        self._has_successful_read = False

        self.models = usb_runtime.get_supported_models()
        self.model_var = tk.StringVar(value="L3251" if "L3251" in self.models else self.models[0])
        self.interface_var = tk.StringVar(value="Otomatik (Önerilen)")

        self.info_vars: dict[str, tk.StringVar] = {
            "device_model": tk.StringVar(value="-"),
            "serial_number": tk.StringVar(value="-"),
            "firmware_version": tk.StringVar(value="-"),
            "status_text": tk.StringVar(value="Yazıcı henüz okunmadı"),
        }
        self.waste_vars: dict[str, tk.DoubleVar] = {}
        self.waste_pct_vars: dict[str, tk.StringVar] = {}

        self._build_ui()
        self._log("Uygulama hazır. Yazıcıyı USB ile bağlayıp 'Yazıcıyı Oku' butonuna basın.")
        self.after(100, self._poll_events)

    def _build_ui(self) -> None:
        outer = ttk.Frame(self, padding=16)
        outer.pack(fill=tk.BOTH, expand=True)

        # Header & controls
        conn_frame = ttk.LabelFrame(outer, text="Bağlantı ve Model", padding=12)
        conn_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(conn_frame, text="Model Seçimi:").grid(row=0, column=0, sticky=tk.W, padx=(0, 8), pady=4)
        self.model_combo = ttk.Combobox(
            conn_frame,
            textvariable=self.model_var,
            values=self.models,
            width=18,
        )
        self.model_combo.grid(row=0, column=1, sticky=tk.W, padx=(0, 16), pady=4)

        ttk.Label(conn_frame, text="USB Arayüzü:").grid(row=0, column=2, sticky=tk.W, padx=(0, 8), pady=4)
        self.iface_combo = ttk.Combobox(
            conn_frame,
            textvariable=self.interface_var,
            values=list(INTERFACE_OPTIONS.keys()),
            state=tk.DISABLED if sys.platform == "win32" else "readonly",
            width=22,
        )
        self.iface_combo.grid(row=0, column=3, sticky=tk.W, pady=4)

        btn_row = ttk.Frame(conn_frame)
        btn_row.grid(row=1, column=0, columnspan=4, sticky=tk.W, pady=(10, 0))

        self.read_btn = ttk.Button(btn_row, text="Yazıcıyı Oku", command=self._on_read)
        self.read_btn.pack(side=tk.LEFT, padx=(0, 10))

        self.reset_btn = ttk.Button(
            btn_row,
            text="Mürekkep Pedini Sıfırla (%0)",
            command=self._on_reset,
            state=tk.DISABLED,
        )
        self.reset_btn.pack(side=tk.LEFT)

        # Printer info
        info_frame = ttk.LabelFrame(outer, text="Yazıcı Bilgileri", padding=12)
        info_frame.pack(fill=tk.X, pady=(0, 10))
        info_frame.columnconfigure(1, weight=1)

        labels = (
            ("Model:", "device_model"),
            ("Seri No:", "serial_number"),
            ("Firmware:", "firmware_version"),
            ("Durum:", "status_text"),
        )
        for row_idx, (title, key) in enumerate(labels):
            ttk.Label(info_frame, text=title, width=12).grid(row=row_idx, column=0, sticky=tk.W, pady=2)
            ttk.Label(info_frame, textvariable=self.info_vars[key]).grid(
                row=row_idx, column=1, sticky=tk.W, pady=2
            )

        # Waste ink counters
        waste_frame = ttk.LabelFrame(outer, text="Mürekkep Pedi Doluluk Oranları", padding=12)
        waste_frame.pack(fill=tk.X, pady=(0, 10))
        waste_frame.columnconfigure(1, weight=1)

        for row_idx, (key, label_text) in enumerate(WASTE_ROWS):
            val_var = tk.DoubleVar(value=0.0)
            pct_var = tk.StringVar(value="-")
            self.waste_vars[key] = val_var
            self.waste_pct_vars[key] = pct_var

            ttk.Label(waste_frame, text=label_text, width=32).grid(
                row=row_idx, column=0, sticky=tk.W, pady=5, padx=(0, 10)
            )
            bar = ttk.Progressbar(
                waste_frame,
                variable=val_var,
                maximum=100.0,
                mode="determinate",
            )
            bar.grid(row=row_idx, column=1, sticky=tk.EW, pady=5, padx=(0, 10))
            ttk.Label(waste_frame, textvariable=pct_var, width=10, anchor=tk.E).grid(
                row=row_idx, column=2, sticky=tk.E, pady=5
            )

        # Log panel
        log_frame = ttk.LabelFrame(outer, text="İşlem Günlüğü", padding=8)
        log_frame.pack(fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(log_frame, height=9, wrap=tk.WORD, state=tk.DISABLED)
        scroll = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scroll.set)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

    def _log(self, message: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{ts}] {message}\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        if busy:
            self.read_btn.configure(state=tk.DISABLED)
            self.reset_btn.configure(state=tk.DISABLED)
            self.model_combo.configure(state=tk.DISABLED)
            self.iface_combo.configure(state=tk.DISABLED)
        else:
            self.read_btn.configure(state=tk.NORMAL)
            self.reset_btn.configure(state=tk.NORMAL if self._has_successful_read else tk.DISABLED)
            self.model_combo.configure(state=tk.NORMAL)
            self.iface_combo.configure(
                state=tk.DISABLED if sys.platform == "win32" else "readonly"
            )

    def _selected_params(self) -> tuple[str, Optional[int]]:
        model = self.model_var.get().strip() or "L3251"
        iface = INTERFACE_OPTIONS.get(self.interface_var.get(), None)
        return model, iface

    def _apply_info(self, info: dict[str, Any]) -> None:
        self.info_vars["device_model"].set(info.get("device_model") or info.get("model_selected") or "-")
        self.info_vars["serial_number"].set(info.get("serial_number") or "-")
        self.info_vars["firmware_version"].set(info.get("firmware_version") or "-")
        err = info.get("errcode") or "Hata yok"
        ready_txt = "Hazır" if info.get("ready") else f"Kilitli / Uyarı ({err})"
        self.info_vars["status_text"].set(ready_txt)

        levels = info.get("waste_ink_levels") or {}
        for key, _ in WASTE_ROWS:
            if key in levels and levels[key] is not None:
                val = float(levels[key])
                self.waste_vars[key].set(min(max(val, 0.0), 100.0))
                self.waste_pct_vars[key].set(f"%{val:.2f}")
            else:
                self.waste_vars[key].set(0.0)
                self.waste_pct_vars[key].set("-")

    def _on_read(self) -> None:
        if self._busy:
            return
        model, iface = self._selected_params()
        self._set_busy(True)
        self._log(f"{model} okunuyor (USB arayüz: {self.interface_var.get()})...")

        def worker() -> None:
            try:
                info = usb_runtime.read_printer_info(model=model, interface=iface)
                self._events.put(("read_ok", info))
            except Exception as exc:
                self._events.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_reset(self) -> None:
        if self._busy or not self._has_successful_read:
            return
        confirmed = messagebox.askyesno(
            "Mürekkep Pedini Sıfırla",
            "Yazıcı içindeki fiziksel mürekkep pedini değiştirdiğinizi veya temizlediğinizi "
            "onaylıyor musunuz?\n\n"
            "Devam ederseniz yazıcı EEPROM'undaki atık mürekkep sayaçları %0'a sıfırlanacaktır.",
            icon=messagebox.WARNING,
        )
        if not confirmed:
            return

        model, iface = self._selected_params()
        self._set_busy(True)
        self._log(f"{model} atık mürekkep sayaçları sıfırlanıyor...")

        def worker() -> None:
            try:
                reset_res = usb_runtime.reset_waste_ink(model=model, interface=iface)
                verify_info = usb_runtime.read_printer_info(model=model, interface=iface)
                self._events.put(("reset_ok", (reset_res, verify_info)))
            except Exception as exc:
                self._events.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _poll_events(self) -> None:
        while True:
            try:
                kind, payload = self._events.get_nowait()
            except queue.Empty:
                break

            self._set_busy(False)
            if kind == "read_ok":
                self._has_successful_read = True
                self.reset_btn.configure(state=tk.NORMAL)
                self._apply_info(payload)
                levels = payload.get("waste_ink_levels", {})
                self._log(
                    f"Okuma başarılı (Arayüz: {payload.get('interface_used')}). "
                    f"Sayaçlar: Ana=%{levels.get('main_waste', '-')}, "
                    f"Kenarlıksız=%{levels.get('borderless_waste', '-')}, "
                    f"Üçüncü=%{levels.get('third_waste', '-')}"
                )
            elif kind == "reset_ok":
                reset_res, verify_info = payload
                self._has_successful_read = True
                self.reset_btn.configure(state=tk.NORMAL)
                self._apply_info(verify_info)
                after = reset_res.get("after", {})
                self._log(
                    f"Sıfırlama tamamlandı ({reset_res.get('written_cells', 0)} hücre yazıldı). "
                    f"Yeni değerler: Ana=%{after.get('main_waste', '-')}, "
                    f"Kenarlıksız=%{after.get('borderless_waste', '-')}, "
                    f"Üçüncü=%{after.get('third_waste', '-')}"
                )
                messagebox.showinfo(
                    "Sıfırlama Tamamlandı",
                    "Mürekkep pedi sayaçları %0'a sıfırlandı!\n\n"
                    "Değişikliğin geçerli olması için şimdi yazıcıyı güç tuşundan "
                    "kapatıp birkaç saniye sonra tekrar açın.",
                )
            elif kind == "error":
                self._log(f"HATA: {payload}")
                messagebox.showerror("İşlem Başarısız", payload)

        self.after(100, self._poll_events)


def main() -> int:
    parser = argparse.ArgumentParser(description="Epson Mürekkep Pedi Sıfırlayıcı")
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Verify bundled resources (libusb, models.pickle, L3251) and exit.",
    )
    args = parser.parse_args()

    if args.smoke_test:
        import pprint

        result = usb_runtime.smoke_test()
        pprint.pprint(result)
        needs_libusb = sys.platform != "win32"
        if not result.get("has_l3251") or (needs_libusb and not result.get("libusb_path")):
            return 1
        return 0

    app = EpsonResetApp()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
