def main():
    EMPLEADO_ROW_BASE = {
        "per_rut":         "11111111-1",
        "per_nombre":       "JUAN PÉREZ",
        "per_fecha_nac":    "1975-03-20",
        "per_sexo":         "MASCULINO",
        "per_salud":        "FONASA",
        "emp_tipo_contrato": "PLANTA",
        "emp_fecha_inicio": "2010-01-01",
    }

    print({**EMPLEADO_ROW_BASE, "per_salud": None})

if __name__ == "__main__":
    main()