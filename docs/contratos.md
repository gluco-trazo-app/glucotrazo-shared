# Contratos de GlucoTrazo v0.1.0

Este documento es normativo y está verificado por `tests/test_contratos_md.py`:
cada bloque `## Modelo: <Nombre>` se valida contra su modelo Pydantic y cada
bloque `## Skill: <id>` se valida contra el modelo de entrada/salida declarado
en `glucotrazo_shared.contracts.skills.SKILLS`.

Aviso médico usado en todos los análisis:

> GlucoTrazo no entrega consejo médico. Ante dudas o valores fuera de lo habitual, consulten a su equipo de salud.

## Modelo: EntradaMensaje

```json
{
  "trace_id": "3f2b8c1e-9a4d-4c7e-8b2a-1d5e6f7a8b9c",
  "usuario_id": "usr_001",
  "texto": "once: pan y medio con palta y un trozo de torta",
  "origen": "texto",
  "fecha_hora": "2026-11-28T18:30:00-03:00"
}
```

## Modelo: Alimento

```json
{
  "nombre": "pan",
  "porcion": "medio pan",
  "carbohidratos_g": 15.0,
  "confianza": "alta"
}
```

## Modelo: RegistroComida

```json
{
  "momento": "once",
  "hora": "18:30",
  "alimentos": [
    {
      "nombre": "pan",
      "porcion": "medio pan",
      "carbohidratos_g": 15.0,
      "confianza": "alta"
    },
    {
      "nombre": "palta",
      "porcion": "un trozo",
      "carbohidratos_g": 2.0,
      "confianza": "alta"
    },
    {
      "nombre": "torta",
      "porcion": "un trozo",
      "carbohidratos_g": 30.0,
      "confianza": "media"
    }
  ],
  "carbohidratos_total_g": 47.0
}
```

## Modelo: MedicionGlucosa

```json
{
  "valor_mg_dl": 182,
  "hora": "22:30",
  "momento": "antes_de_dormir",
  "valido": true,
  "motivo_rechazo": null,
  "alerta": null
}
```

## Modelo: ResumenDia

```json
{
  "fecha": "2026-11-28",
  "valor_mg_dl": 182,
  "meta_mg_dl": 150,
  "diferencia": 32,
  "comidas_destacadas": [
    "once: pan y medio con palta y un trozo de torta"
  ],
  "datos_faltantes": [],
  "asociaciones": [
    "La once incluyó torta, lo que coincidió con la glucosa de 182 mg/dL."
  ],
  "aviso_medico": "GlucoTrazo no entrega consejo médico. Ante dudas o valores fuera de lo habitual, consulten a su equipo de salud."
}
```

## Modelo: PreguntaFaltante

```json
{
  "pregunta": "¿Qué comiste en la once?",
  "dato_faltante": "alimentos"
}
```

## Modelo: Indicadores

```json
{
  "desde": "2026-11-22",
  "hasta": "2026-11-28",
  "promedio": 158.5,
  "maximo": 182,
  "pct_bajo_meta": 42.9,
  "dias_seguidos_sobre_meta": 2,
  "carbohidratos_por_momento": {
    "desayuno": 30.0,
    "once": 47.0
  },
  "alimentos_dias_altos": ["torta"],
  "alimentos_dias_bajos": ["ensalada"],
  "constancia_pct": 85.7
}
```

## Modelo: ErrorInfo

```json
{
  "codigo": "ENTRADA_INVALIDA",
  "mensaje": "El texto no puede estar vacío."
}
```

## Modelo: RespuestaUsuario

```json
{
  "texto": "Registré tu once: pan y medio con palta y un trozo de torta.",
  "tipo": "registro_comida",
  "registro_id": "11111111-1111-4111-8111-111111111111"
}
```

## Modelo: SolicitudResumen

```json
{
  "usuario_id": "usr_001",
  "fecha": "2026-11-28"
}
```

## Modelo: GuardarComida

```json
{
  "usuario_id": "usr_001",
  "trace_id": "3f2b8c1e-9a4d-4c7e-8b2a-1d5e6f7a8b9c",
  "fecha": "2026-11-28",
  "origen": "texto",
  "registro": {
    "momento": "once",
    "hora": "18:30",
    "alimentos": [
      {
        "nombre": "pan",
        "porcion": "medio pan",
        "carbohidratos_g": 15.0,
        "confianza": "alta"
      },
      {
        "nombre": "palta",
        "porcion": "un trozo",
        "carbohidratos_g": 2.0,
        "confianza": "alta"
      },
      {
        "nombre": "torta",
        "porcion": "un trozo",
        "carbohidratos_g": 30.0,
        "confianza": "media"
      }
    ],
    "carbohidratos_total_g": 47.0
  }
}
```

## Modelo: GuardarMedicion

```json
{
  "usuario_id": "usr_001",
  "trace_id": "3f2b8c1e-9a4d-4c7e-8b2a-1d5e6f7a8b9c",
  "fecha": "2026-11-28",
  "origen": "texto",
  "medicion": {
    "valor_mg_dl": 182,
    "hora": "22:30",
    "momento": "antes_de_dormir",
    "valido": true,
    "motivo_rechazo": null,
    "alerta": null
  }
}
```

## Modelo: GuardarResumen

```json
{
  "usuario_id": "usr_001",
  "trace_id": "3f2b8c1e-9a4d-4c7e-8b2a-1d5e6f7a8b9c",
  "resumen": {
    "fecha": "2026-11-28",
    "valor_mg_dl": 182,
    "meta_mg_dl": 150,
    "diferencia": 32,
    "comidas_destacadas": [
      "once: pan y medio con palta y un trozo de torta"
    ],
    "datos_faltantes": [],
    "asociaciones": [
      "La once incluyó torta, lo que coincidió con la glucosa de 182 mg/dL."
    ],
    "aviso_medico": "GlucoTrazo no entrega consejo médico. Ante dudas o valores fuera de lo habitual, consulten a su equipo de salud."
  }
}
```

## Modelo: RegistroGuardado

```json
{
  "id": "11111111-1111-4111-8111-111111111111"
}
```

## Modelo: ComidaGuardada

```json
{
  "id": "22222222-2222-4222-8222-222222222222",
  "fecha": "2026-11-28",
  "momento": "once",
  "hora": "18:30",
  "alimentos": [
    {
      "nombre": "pan",
      "porcion": "medio pan",
      "carbohidratos_g": 15.0,
      "confianza": "alta"
    },
    {
      "nombre": "palta",
      "porcion": "un trozo",
      "carbohidratos_g": 2.0,
      "confianza": "alta"
    },
    {
      "nombre": "torta",
      "porcion": "un trozo",
      "carbohidratos_g": 30.0,
      "confianza": "media"
    }
  ],
  "carbohidratos_total_g": 47.0
}
```

## Modelo: MedicionGuardada

```json
{
  "id": "33333333-3333-4333-8333-333333333333",
  "fecha": "2026-11-28",
  "valor_mg_dl": 182,
  "hora": "22:30",
  "momento": "antes_de_dormir",
  "valido": true,
  "motivo_rechazo": null,
  "alerta": null
}
```

## Modelo: DiaDetalle

```json
{
  "fecha": "2026-11-28",
  "comidas": [
    {
      "id": "22222222-2222-4222-8222-222222222222",
      "fecha": "2026-11-28",
      "momento": "once",
      "hora": "18:30",
      "alimentos": [
        {
          "nombre": "pan",
          "porcion": "medio pan",
          "carbohidratos_g": 15.0,
          "confianza": "alta"
        },
        {
          "nombre": "palta",
          "porcion": "un trozo",
          "carbohidratos_g": 2.0,
          "confianza": "alta"
        },
        {
          "nombre": "torta",
          "porcion": "un trozo",
          "carbohidratos_g": 30.0,
          "confianza": "media"
        }
      ],
      "carbohidratos_total_g": 47.0
    }
  ],
  "mediciones": [
    {
      "id": "33333333-3333-4333-8333-333333333333",
      "fecha": "2026-11-28",
      "valor_mg_dl": 182,
      "hora": "22:30",
      "momento": "antes_de_dormir",
      "valido": true,
      "motivo_rechazo": null,
      "alerta": null
    }
  ],
  "resumen": {
    "fecha": "2026-11-28",
    "valor_mg_dl": 182,
    "meta_mg_dl": 150,
    "diferencia": 32,
    "comidas_destacadas": [
      "once: pan y medio con palta y un trozo de torta"
    ],
    "datos_faltantes": [],
    "asociaciones": [
      "La once incluyó torta, lo que coincidió con la glucosa de 182 mg/dL."
    ],
    "aviso_medico": "GlucoTrazo no entrega consejo médico. Ante dudas o valores fuera de lo habitual, consulten a su equipo de salud."
  }
}
```

## Modelo: Historial

```json
{
  "usuario_id": "usr_001",
  "meta_mg_dl": 150,
  "desde": "2026-11-22",
  "hasta": "2026-11-28",
  "dias": [
    {
      "fecha": "2026-11-28",
      "comidas": [
        {
          "id": "22222222-2222-4222-8222-222222222222",
          "fecha": "2026-11-28",
          "momento": "once",
          "hora": "18:30",
          "alimentos": [
            {
              "nombre": "pan",
              "porcion": "medio pan",
              "carbohidratos_g": 15.0,
              "confianza": "alta"
            },
            {
              "nombre": "palta",
              "porcion": "un trozo",
              "carbohidratos_g": 2.0,
              "confianza": "alta"
            },
            {
              "nombre": "torta",
              "porcion": "un trozo",
              "carbohidratos_g": 30.0,
              "confianza": "media"
            }
          ],
          "carbohidratos_total_g": 47.0
        }
      ],
      "mediciones": [
        {
          "id": "33333333-3333-4333-8333-333333333333",
          "fecha": "2026-11-28",
          "valor_mg_dl": 182,
          "hora": "22:30",
          "momento": "antes_de_dormir",
          "valido": true,
          "motivo_rechazo": null,
          "alerta": null
        }
      ],
      "resumen": {
        "fecha": "2026-11-28",
        "valor_mg_dl": 182,
        "meta_mg_dl": 150,
        "diferencia": 32,
        "comidas_destacadas": [
          "once: pan y medio con palta y un trozo de torta"
        ],
        "datos_faltantes": [],
        "asociaciones": [
          "La once incluyó torta, lo que coincidió con la glucosa de 182 mg/dL."
        ],
        "aviso_medico": "GlucoTrazo no entrega consejo médico. Ante dudas o valores fuera de lo habitual, consulten a su equipo de salud."
      }
    }
  ]
}
```

## Modelo: SolicitudPrediccion

```json
{
  "historial": {
    "usuario_id": "usr_001",
    "meta_mg_dl": 150,
    "desde": "2026-11-22",
    "hasta": "2026-11-28",
    "dias": [
      {
        "fecha": "2026-11-22",
        "comidas": [],
        "mediciones": [],
        "resumen": null
      }
    ]
  },
  "fecha_objetivo": "2026-11-29"
}
```

## Modelo: Prediccion

```json
{
  "disponible": true,
  "faltan_dias": 0,
  "rango_min": 150,
  "rango_max": 190,
  "prob_superar_meta": 0.62,
  "mae_modelo": 18.4,
  "mae_linea_base": 24.1,
  "aviso_medico": "GlucoTrazo no entrega consejo médico. Ante dudas o valores fuera de lo habitual, consulten a su equipo de salud."
}
```

## Modelo: SolicitudA2A

```json
{
  "skill": "comidas.interpretar_comida",
  "usuario_id": "usr_001",
  "trace_id": "3f2b8c1e-9a4d-4c7e-8b2a-1d5e6f7a8b9c",
  "input": {
    "trace_id": "3f2b8c1e-9a4d-4c7e-8b2a-1d5e6f7a8b9c",
    "usuario_id": "usr_001",
    "texto": "once: pan y medio con palta y un trozo de torta",
    "origen": "texto",
    "fecha_hora": "2026-11-28T18:30:00-03:00"
  }
}
```

## Modelo: RespuestaA2A

```json
{
  "ok": true,
  "data": {
    "momento": "once",
    "hora": "18:30",
    "alimentos": [
      {
        "nombre": "pan",
        "porcion": "medio pan",
        "carbohidratos_g": 15.0,
        "confianza": "alta"
      },
      {
        "nombre": "palta",
        "porcion": "un trozo",
        "carbohidratos_g": 2.0,
        "confianza": "alta"
      },
      {
        "nombre": "torta",
        "porcion": "un trozo",
        "carbohidratos_g": 30.0,
        "confianza": "media"
      }
    ],
    "carbohidratos_total_g": 47.0
  },
  "error": null
}
```

## Skill: orquestador.procesar_mensaje

### Solicitud

```json
{
  "trace_id": "3f2b8c1e-9a4d-4c7e-8b2a-1d5e6f7a8b9c",
  "usuario_id": "usr_001",
  "texto": "once: pan y medio con palta y un trozo de torta",
  "origen": "texto",
  "fecha_hora": "2026-11-28T18:30:00-03:00"
}
```

### Respuesta

```json
{
  "texto": "Registré tu once: pan y medio con palta y un trozo de torta.",
  "tipo": "registro_comida",
  "registro_id": "11111111-1111-4111-8111-111111111111"
}
```

## Skill: comidas.interpretar_comida

### Solicitud

```json
{
  "trace_id": "3f2b8c1e-9a4d-4c7e-8b2a-1d5e6f7a8b9c",
  "usuario_id": "usr_001",
  "texto": "once: pan y medio con palta y un trozo de torta",
  "origen": "texto",
  "fecha_hora": "2026-11-28T18:30:00-03:00"
}
```

### Respuesta

```json
{
  "momento": "once",
  "hora": "18:30",
  "alimentos": [
    {
      "nombre": "pan",
      "porcion": "medio pan",
      "carbohidratos_g": 15.0,
      "confianza": "alta"
    },
    {
      "nombre": "palta",
      "porcion": "un trozo",
      "carbohidratos_g": 2.0,
      "confianza": "alta"
    },
    {
      "nombre": "torta",
      "porcion": "un trozo",
      "carbohidratos_g": 30.0,
      "confianza": "media"
    }
  ],
  "carbohidratos_total_g": 47.0
}
```

## Skill: glucosa.interpretar_medicion

### Solicitud — "glucosa 182 antes de dormir"

```json
{
  "trace_id": "3f2b8c1e-9a4d-4c7e-8b2a-1d5e6f7a8b9c",
  "usuario_id": "usr_001",
  "texto": "glucosa 182 antes de dormir",
  "origen": "texto",
  "fecha_hora": "2026-11-28T22:30:00-03:00"
}
```

### Respuesta — "glucosa 182 antes de dormir"

```json
{
  "valor_mg_dl": 182,
  "hora": "22:30",
  "momento": "antes_de_dormir",
  "valido": true,
  "motivo_rechazo": null,
  "alerta": null
}
```

### Solicitud — "glucosa 2230"

```json
{
  "trace_id": "4a3c9d2f-8b5e-4d8a-9c3b-2e6f7a8b9c0d",
  "usuario_id": "usr_001",
  "texto": "glucosa 2230",
  "origen": "texto",
  "fecha_hora": "2026-11-28T22:31:00-03:00"
}
```

### Respuesta — "glucosa 2230"

```json
{
  "valor_mg_dl": null,
  "hora": "22:31",
  "momento": "antes_de_dormir",
  "valido": false,
  "motivo_rechazo": "El valor 2230 está fuera del rango válido de 20 a 600 mg/dL.",
  "alerta": null
}
```

## Skill: analista.resumen_dia

### Solicitud

```json
{
  "usuario_id": "usr_001",
  "fecha": "2026-11-28"
}
```

### Respuesta

```json
{
  "fecha": "2026-11-28",
  "valor_mg_dl": 182,
  "meta_mg_dl": 150,
  "diferencia": 32,
  "comidas_destacadas": [
    "once: pan y medio con palta y un trozo de torta"
  ],
  "datos_faltantes": [],
  "asociaciones": [
    "La once incluyó torta, lo que coincidió con la glucosa de 182 mg/dL."
  ],
  "aviso_medico": "GlucoTrazo no entrega consejo médico. Ante dudas o valores fuera de lo habitual, consulten a su equipo de salud."
}
```

## Skill: analista.responder_pregunta

### Solicitud

```json
{
  "trace_id": "5b4d0e3a-9c6f-4e9b-8d4c-3f7a8b9c0d1e",
  "usuario_id": "usr_001",
  "texto": "¿Cómo estuvo el día de ayer?",
  "origen": "texto",
  "fecha_hora": "2026-11-29T09:15:00-03:00"
}
```

### Respuesta

```json
{
  "texto": "Ayer registraste una once y una glucosa de 182 mg/dL antes de dormir, 32 mg/dL sobre la meta de 150.",
  "tipo": "resumen",
  "registro_id": null
}
```
