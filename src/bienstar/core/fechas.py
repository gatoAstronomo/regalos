from datetime import date

def es_elegible_regalo_anual(fecha_nac: date, año_regalo: int, edad_max: int) -> bool:
    """
    Elegibilidad basada en si cumple edad_max durante el año del regalo.
    El municipio entrega regalo si el hijo cumple <= edad_max EN ESE AÑO.
    """
    edad_en_año_regalo = año_regalo - fecha_nac.year
    return edad_en_año_regalo <= edad_max