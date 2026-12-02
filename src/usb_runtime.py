"""Cross-platform USB runtime wrapper around epson_print_conf and epson_usb."""

from __future__ import annotations

import os
import pickle
import sys
from pathlib import Path
from typing import Any, Callable, Optional


def get_base_dir() -> Path:
    """Return the root directory for bundled or source resources."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


BASE_DIR = get_base_dir()
VENDOR_DIR = BASE_DIR / "vendor"
if str(VENDOR_DIR) not in sys.path:
    sys.path.insert(0, str(VENDOR_DIR))

from epson_print_conf import EpsonPrinter  # noqa: E402
from epson_usb_bridge import usb_printer  # noqa: E402


def configure_libusb() -> Optional[str]:
    """Locate bundled libusb shared library and expose it via EPSON_USB_LIBUSB."""
    existing = os.environ.get("EPSON_USB_LIBUSB")
    if existing and os.path.exists(existing):
        return existing

    lib_names = {
        "darwin": ("libusb-1.0.dylib", "libusb-1.0.0.dylib"),
        "win32": ("libusb-1.0.dll", "libusb-1.0.x64.dll"),
    }.get(sys.platform, ("libusb-1.0.so.0", "libusb-1.0.so"))

    candidates: list[Path] = []
    try:
        import libusb_package

        pkg_path = libusb_package.get_library_path()
        if pkg_path:
            candidates.append(Path(pkg_path))
    except Exception:
        pass

    for name in lib_names:
        candidates.append(BASE_DIR / name)
        candidates.append(BASE_DIR / "libusb_package" / name)
        candidates.append(BASE_DIR.parent / "Frameworks" / name)

    for candidate in candidates:
        if candidate.exists():
            resolved = str(candidate.resolve())
            os.environ["EPSON_USB_LIBUSB"] = resolved
            return resolved

    try:
        from epson_usb.backends.libusb import libusb_library_path

        return libusb_library_path()
    except Exception:
        return None


def get_models_pickle_path() -> Path:
    """Return the path to the generated devices pickle database."""
    return BASE_DIR / "data" / "models.pickle"


def load_models_conf() -> dict[str, Any]:
    """Load extra printer definitions from data/models.pickle."""
    pickle_path = get_models_pickle_path()
    if not pickle_path.exists():
        return {}
    with pickle_path.open("rb") as fh:
        data = pickle.load(fh)
    if isinstance(data, dict) and "PRINTER_CONFIG" in data and isinstance(data["PRINTER_CONFIG"], dict):
        return data["PRINTER_CONFIG"]
    return data if isinstance(data, dict) else {}


def _merge_model_names() -> list[str]:
    """Return sorted list of supported printer models (including aliases)."""
    names: set[str] = set()
    for source in (EpsonPrinter.PRINTER_CONFIG, load_models_conf()):
        for model_name, cfg in source.items():
            if not isinstance(cfg, dict) or "read_key" not in cfg:
                continue
            names.add(model_name)
            for alias in cfg.get("alias", []) or []:
                names.add(alias)
    return sorted(names)


def get_supported_models() -> list[str]:
    """Return all supported model names, putting L3251 first if available."""
    models = _merge_model_names()
    if "L3251" in models:
        models.remove("L3251")
        models.insert(0, "L3251")
    return models


def _interface_candidates(interface: Optional[int]) -> list[Optional[int]]:
    """Choose USB interface order; macOS blocks interface 0 via kernel driver."""
    if interface is not None:
        return [interface]
    if sys.platform == "darwin":
        return [1, None, 2]
    return [None]


def _translate_usb_error(exc: Exception) -> str:
    """Turn low-level USB errors into clear Turkish guidance."""
    msg = str(exc)
    lower = msg.lower()
    if "access" in lower or "denied" in lower or "permission" in lower:
        return (
            "USB arayüzüne erişim reddedildi. 'Arayüz 1' veya 'Otomatik' seçeneğini deneyin; "
            "yazıcının yazdırma kuyruğunun meşgul olmadığından emin olun.\n"
            f"Detay: {msg}"
        )
    if "no epson printer" in lower or "not found" in lower:
        return (
            "USB üzerinden Epson yazıcı bulunamadı. Yazıcının açık ve USB kablosunun "
            "bilgisayara doğrudan bağlı olduğundan emin olun.\n"
            f"Detay: {msg}"
        )
    if "d4 init failed" in lower or "timeout" in lower:
        return (
            "Yazıcıyla D4 iletişimi kurulamadı (zaman aşımı). Farklı bir USB arayüzü "
            "(ör. Arayüz 1 veya 2) seçip tekrar deneyin.\n"
            f"Detay: {msg}"
        )
    return f"USB iletişim hatası: {msg}"


def _run_with_printer(
    model: str,
    interface: Optional[int],
    action: Callable[[Any], dict[str, Any]],
) -> dict[str, Any]:
    """Open UsbEpsonPrinter trying interface candidates and run action."""
    configure_libusb()
    conf_dict = load_models_conf()
    usb_cls = usb_printer(EpsonPrinter)

    last_error: Optional[Exception] = None
    for iface in _interface_candidates(interface):
        kwargs: dict[str, Any] = {
            "conf_dict": conf_dict,
            "model": model,
        }
        if iface is not None and sys.platform != "win32":
            kwargs["interface"] = iface

        printer = usb_cls(**kwargs)
        try:
            result = action(printer)
            result["interface_used"] = iface if iface is not None else "Otomatik"
            return result
        except TimeoutError as exc:
            last_error = exc
            continue
        finally:
            printer.close()

    if last_error is not None:
        raise RuntimeError(_translate_usb_error(last_error)) from last_error
    raise RuntimeError("Yazıcı ile bağlantı kurulamadı.")


def read_printer_info(model: str = "L3251", interface: Optional[int] = None) -> dict[str, Any]:
    """Read identification, firmware, status, and waste ink counters over USB."""

    def _action(printer: Any) -> dict[str, Any]:
        dev_id = printer.get_device_identification() or {}
        firmware = printer.get_firmware_version() or "-"
        status = printer.get_printer_status() or {}
        serial = status.get("serial_number_info") or printer.get_serial_number() or "-"
        waste = printer.get_waste_ink_levels()
        if waste is None:
            raise RuntimeError("Atık mürekkep sayaçları okunamadı (EEPROM kilidi veya model uyumsuzluğu).")
        return {
            "model_selected": model,
            "device_model": ", ".join(dev_id.get("Model", [])) if isinstance(dev_id, dict) else str(dev_id),
            "description": ", ".join(dev_id.get("Description", [])) if isinstance(dev_id, dict) else "",
            "serial_number": serial,
            "firmware_version": firmware,
            "ready": bool(status.get("ready")),
            "errcode": status.get("errcode") or "Hata yok",
            "status": status.get("status"),
            "waste_ink_levels": waste,
        }

    return _run_with_printer(model=model, interface=interface, action=_action)


def reset_waste_ink(model: str = "L3251", interface: Optional[int] = None) -> dict[str, Any]:
    """Reset waste ink counters to 0% and verify by re-reading levels."""

    def _action(printer: Any) -> dict[str, Any]:
        before = printer.get_waste_ink_levels()
        if before is None:
            raise RuntimeError("Sıfırlama öncesi sayaçlar okunamadı.")
        report: list[Any] = []
        ok = printer.reset_waste_ink_levels(report=report)
        if not ok:
            raise RuntimeError(
                "Sıfırlama komutu yazıcı tarafından reddedildi veya doğrulanamadı. "
                "Bu modelin firmware'i EEPROM yazmayı kilitliyor olabilir."
            )
        after = printer.get_waste_ink_levels()
        return {
            "model_selected": model,
            "before": before,
            "after": after or {},
            "written_cells": len(report),
        }

    return _run_with_printer(model=model, interface=interface, action=_action)


def smoke_test() -> dict[str, Any]:
    """Verify bundled resources (libusb, models.pickle, L3251 profile) without hardware."""
    libusb_path = configure_libusb()
    models = get_supported_models()
    conf = load_models_conf()
    usb_cls = usb_printer(EpsonPrinter)
    probe = usb_cls(conf_dict=conf, model="L3251")
    has_l3251 = bool(getattr(probe, "parm", None)) and "waste_reset_commit" in probe.parm
    return {
        "base_dir": str(BASE_DIR),
        "libusb_path": libusb_path,
        "models_count": len(models),
        "has_l3251": has_l3251,
        "waste_reset_commit": probe.parm.get("waste_reset_commit") if has_l3251 else None,
    }


if __name__ == "__main__":
    import pprint

    print("Smoke test:")
    pprint.pprint(smoke_test())
    print("\nReading live USB printer (L3251):")
    pprint.pprint(read_printer_info("L3251"))
