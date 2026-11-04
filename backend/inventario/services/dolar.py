"""
Cliente para obtener el valor del dólar observado (USD → CLP).
Usa mindicador.cl (gratuita, sin API key) con caché en memoria de 1 hora.
"""
import time
import urllib.request
import json
from datetime import date


_CACHE = {'valor': None, 'fecha': None, 'timestamp': 0}
_TTL_SEGUNDOS = 3600  # 1 hora


def obtener_dolar_clp():
    """
    Devuelve un dict con:
      - valor: float (CLP por 1 USD)
      - fecha: str ISO (YYYY-MM-DD) del valor publicado
      - fuente: 'mindicador.cl'
      - cacheado: bool
    Si la API falla, retorna un valor de respaldo (fallback) para no romper la vista.
    """
    ahora = time.time()
    if _CACHE['valor'] is not None and (ahora - _CACHE['timestamp']) < _TTL_SEGUNDOS:
        return {
            'valor': _CACHE['valor'],
            'fecha': _CACHE['fecha'],
            'fuente': 'mindicador.cl',
            'cacheado': True,
        }

    try:
        with urllib.request.urlopen('https://mindicador.cl/api/dolar', timeout=5) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        serie = data.get('serie') or []
        if not serie:
            raise ValueError('Respuesta sin serie de datos')
        ultimo = serie[0]
        valor = float(ultimo['valor'])
        fecha = ultimo['fecha'][:10]

        _CACHE.update({'valor': valor, 'fecha': fecha, 'timestamp': ahora})
        return {
            'valor': valor,
            'fecha': fecha,
            'fuente': 'mindicador.cl',
            'cacheado': False,
        }
    except Exception as e:
        print(f"[BI] Error consultando mindicador.cl: {e}")
        # Fallback: último valor conocido o un valor razonable
        return {
            'valor': _CACHE['valor'] or 950.0,
            'fecha': _CACHE['fecha'] or date.today().isoformat(),
            'fuente': 'fallback',
            'cacheado': True,
        }
