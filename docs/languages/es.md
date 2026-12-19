# Wardnote · Desidentificación local de notas clínicas

[Wardnote](../../README.md) · [English](en.md) · [中文（简体）](zh.md) · [हिन्दी](hi.md) · [Español](es.md) · [العربية](ar.md) · [Français](fr.md) · [বাংলা](bn.md) · [Português](pt.md) · [Bahasa Indonesia](id.md) · [اردو](ur.md)

Una profesión poco común y la ruta hasta una aldea pueden identificar a alguien incluso después de ocultar el nombre y el número de historia. Con esta nota ficticia puede practicar cómo quitar esas pistas sin perder la dosis ni el plazo de seguimiento.

![El original y la propuesta muestran el puente de la aldea seleccionado para ocultarlo](../images/review-es.png)

## Iniciar en modo hospital

[Descargue el ZIP](https://github.com/ashwin5297/Wardnote-/archive/refs/heads/main.zip) y descomprímalo. Instale Python 3.10 o posterior. Abra una terminal en la carpeta que contiene `app.py` y ejecute los comandos de su sistema.

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe check_offline.py
.\.venv\Scripts\python.exe app.py ui --hospital-mode
```

**macOS / Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python check_offline.py
.venv/bin/python app.py ui --hospital-mode
```

Abra [127.0.0.1:8765](http://127.0.0.1:8765). En **Final review language**, elija **Español**. Algunos menús siguen en inglés. El texto clínico no se traduce. Para las imágenes, instale el paquete local `spa` de Tesseract y coteje el resultado con el original.

## Probar con una nota ficticia

Elija **Import documents → Paste text**, pegue esta nota y pulse **Extract text**.

```text
Nombre del paciente: Nombre Ficticio
Número de historia clínica: EX-ES-91
Dirección: Villa Ejemplo
Teléfono: 0000000000
Fecha de nacimiento: 04/07/1931
Edad: 94
Profesión: relojero | Dosis: metformina 500 mg
Ruta: el puente de la aldea
Plan: Sin vómitos. Control en 48 horas.
```

1. Revise la edad y la profesión por separado. Oculte ambos datos mediante **Revisar hallazgos → Ocultar dato privado → Aplicar decisiones**.
2. Pulse **Comparar y aprobar**. En el texto propuesto, seleccione **el puente de la aldea** y pulse **Ocultar → Aplicar cambio**. La ruta se sustituye por `<PRIVATE>` y el original se conserva.
3. Compruebe que se mantienen la metformina de 500 mg, la ausencia de vómitos y el control en 48 horas. Tras cada cambio, vuelva a comparar ambos textos. Solo un revisor autorizado debe completar los cuatro controles y pulsar **Aprobar registro**. Si tiene dudas, omita el registro.

Para investigación farmacológica, exporte las citas revisadas en CSV o JSON. Para entrenar MedGemma, revise la conversación completa antes de utilizar el JSONL.

## Proteger los datos del paciente

El modo hospital desactiva la IA externa y la copia integrada. Guarde las descargas en una carpeta cifrada sin sincronización en la nube. Borrar la sesión no elimina las descargas. Valide los formularios de su hospital con datos ficticios. Nunca publique datos de pacientes en GitHub.

[README](../../README.md) · [User guide (English)](../user-guide.md) · [JSONL](../../examples/synthetic-languages.jsonl)
