"""Configuración de IA con una credencial cifrada por proveedor.

Todo se maneja desde el panel de la app. La llave que cifra las credenciales se obtiene sola:
QA_MASTER_KEY si existe y es válida; en la nube, una derivada de SUPABASE_SERVICE_ROLE_KEY; si no, config/ia.key.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import time
from pathlib import Path
from threading import RLock
from typing import Any

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app import storage

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_FILE = BASE_DIR / "config" / "ia.json"
LLAVE_FILE = BASE_DIR / "config" / "ia.key"   # fuera de Git
_LOCK = RLock()

PROVEEDORES = {
    "deepseek": {
        "nombre": "DeepSeek",
        "modelos": ["deepseek-flash", "deepseek-v4-pro", "deepseek-chat"],
        "url_base": "https://api.deepseek.com/v1",
        "variable": "DEEPSEEK_API_KEY",
    },
    "openai": {
        "nombre": "ChatGPT (OpenAI)",
        "modelos": ["gpt-6-luna", "gpt-6.1-terra"],
        "url_base": "https://api.openai.com/v1",
        "variable": "OPENAI_API_KEY",
    },
    "anthropic": {
        "nombre": "Claude (Anthropic)",
        "modelos": ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-haiku-4-5-20251001"],
        "url_base": "https://api.anthropic.com/v1",
        "variable": "ANTHROPIC_API_KEY",
    },
}


class ConfigIAError(ValueError):
    """La selección o la credencial requiere una corrección del usuario."""


def validar_proveedor(proveedor: str) -> None:
    if proveedor not in PROVEEDORES:
        raise ConfigIAError("Selecciona OpenAI, DeepSeek o Claude.")


def _llave_valida(llave: bytes) -> bool:
    try:
        return bool(Fernet(llave))
    except ValueError:
        return False


def _fernet(crear: bool = False) -> MultiFernet:
    """Cifra con la primera llave y descifra con cualquiera de las disponibles."""
    llaves = []
    if (key := os.getenv("QA_MASTER_KEY", "").strip()) and _llave_valida(key.encode()):
        llaves.append(key.encode())
    if storage.nube():   # el disco de la nube se borra al reiniciar: la llave no puede vivir solo ahí
        llaves.append(base64.urlsafe_b64encode(hashlib.sha256(b"qa-ia:" + storage.KEY.encode()).digest()))
    if LLAVE_FILE.exists():
        llaves.append(LLAVE_FILE.read_bytes().strip())
    elif crear and not llaves:
        LLAVE_FILE.parent.mkdir(parents=True, exist_ok=True)
        llaves.append(Fernet.generate_key())
        with open(os.open(LLAVE_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            f.write(llaves[0])
    if not llaves:
        raise ConfigIAError("No hay una llave para leer las claves guardadas. Vuelve a pegar la API key.")
    try:
        return MultiFernet([Fernet(k) for k in llaves])
    except ValueError as exc:
        raise ConfigIAError("El archivo config/ia.key está dañado. Bórralo y vuelve a pegar la API key.") from exc


def cifrado_credenciales(*, crear: bool = False) -> MultiFernet:
    """Llave de credenciales del servidor, compartida con otros módulos de QA."""
    with _LOCK:
        return _fernet(crear=crear)


def _huella(api_key: str) -> str:
    return hashlib.sha256(api_key.encode()).hexdigest()[:16]


def _leer() -> dict[str, Any]:
    if storage.nube() and not CONFIG_FILE.exists():
        storage.bajar(CONFIG_FILE)
    try:
        raw = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raw = {}
    if not isinstance(raw, dict):
        raise RuntimeError("La configuración de IA no tiene el formato esperado.")

    proveedor = raw.get("proveedor") or "deepseek"
    validar_proveedor(proveedor)
    perfiles = raw.get("proveedores")
    if perfiles is None:
        campos = ("modelo", "api_key_cifrada", "caducada", "error_caducada", "actualizado")
        perfiles = {proveedor: {k: raw[k] for k in campos if k in raw}} if raw else {}
    if not isinstance(perfiles, dict) or any(not isinstance(v, dict) for v in perfiles.values()):
        raise RuntimeError("La configuración de IA no tiene el formato esperado.")
    return {"proveedor": proveedor, "proveedores": perfiles}


def _escribir(data: dict[str, Any]) -> None:
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(CONFIG_FILE)
    storage.sincronizar_archivo(CONFIG_FILE)


def _config(data: dict[str, Any], proveedor: str) -> dict[str, Any]:
    validar_proveedor(proveedor)
    conf = PROVEEDORES[proveedor]
    raw = data["proveedores"].get(proveedor, {})
    api_key = ""
    if raw.get("api_key_cifrada"):
        try:
            api_key = _fernet().decrypt(raw["api_key_cifrada"].encode()).decode()
        except (InvalidToken, ConfigIAError):
            pass
    if not api_key:
        api_key = os.getenv(conf["variable"], "").strip()

    modelo_default = os.getenv("QA_MODELO", "").strip() if proveedor == "deepseek" else ""
    return {
        "proveedor": proveedor,
        "modelo": raw.get("modelo") or modelo_default or conf["modelos"][0],
        "api_key": api_key,
        "clave_guardada": bool(raw.get("api_key_cifrada")),
        # solo si la clave rechazada es la que se usa ahora
        "caducada": bool(raw.get("caducada")) and raw.get("huella_caducada", _huella(api_key)) == _huella(api_key),
        "error_caducada": raw.get("error_caducada", ""),
    }


def cargar(proveedor: str | None = None) -> dict[str, Any]:
    with _LOCK:
        data = _leer()
        return _config(data, proveedor if proveedor is not None else data["proveedor"])


def _enmascarar(key: str) -> str:
    if not key:
        return ""
    return "••••••••" + (key[-4:] if len(key) > 8 else "")


def estado() -> dict[str, Any]:
    with _LOCK:
        data = _leer()
        perfiles = []
        for proveedor, conf in PROVEEDORES.items():
            cfg = _config(data, proveedor)
            key = cfg["api_key"]
            perfiles.append({
                "proveedor": proveedor,
                "nombre": conf["nombre"],
                "modelo": cfg["modelo"],
                "modelos": list(dict.fromkeys([*conf["modelos"], cfg["modelo"]])),
                "conectado": bool(key) and not cfg["caducada"],
                "caducada": cfg["caducada"],
                "error_caducada": cfg["error_caducada"],
                "key_enmascarada": _enmascarar(key),
                "tiene_key": bool(key),
                "clave_guardada": cfg["clave_guardada"],
            })
        activo = next(p for p in perfiles if p["proveedor"] == data["proveedor"])
        return {**activo, "proveedores": perfiles}


def guardar(proveedor: str, modelo: str, api_key: str) -> None:
    with _LOCK:
        data = _leer()
        actual = _config(data, proveedor)
        opciones = data["proveedores"].setdefault(proveedor, {})
        if api_key:
            opciones.update(
                api_key_cifrada=_fernet(crear=True).encrypt(api_key.encode()).decode(),
                caducada=False,
                error_caducada="",
            )
        elif not actual["api_key"]:
            raise ConfigIAError("Pega una API key para conectar este proveedor.")
        opciones.update(modelo=modelo, actualizado=time.strftime("%Y-%m-%d %H:%M:%S"))
        data["proveedor"] = proveedor
        _escribir(data)


def borrar(proveedor: str | None = None) -> None:
    with _LOCK:
        data = _leer()
        proveedor = proveedor if proveedor is not None else data["proveedor"]
        validar_proveedor(proveedor)
        perfil = data["proveedores"].get(proveedor)
        if perfil and perfil.get("api_key_cifrada"):
            perfil.pop("api_key_cifrada")
            perfil.update(caducada=False, error_caducada="")
            _escribir(data)


def marcar_caducada(proveedor: str, api_key: str, error: str = "401") -> None:
    with _LOCK:
        data = _leer()
        if _config(data, proveedor)["api_key"] != api_key:
            return
        perfil = data["proveedores"].setdefault(proveedor, {})
        perfil.update(caducada=True, error_caducada=error, huella_caducada=_huella(api_key))
        _escribir(data)