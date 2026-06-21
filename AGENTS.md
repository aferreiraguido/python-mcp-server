# Estado del proyecto - Python MCP Server (iteración 3)

## Contexto

Se implementaron 8 nuevas tools de análisis estático para Python, enfocadas en darle a un agente la máxima información **determinista** para entender un proyecto: qué hace, qué necesita, con qué interactúa, qué puede fallar, y qué está verificado.

## Nuevas herramientas implementadas (src/pymcp/tools/)

| # | Tool | Archivo | Estado |
|---|------|---------|--------|
| 1 | `find_entry_points` | `find_entry_points.py` | ✅ |
| 2 | `list_api_endpoints` | `list_api_endpoints.py` | ✅ |
| 3 | `extract_environment_dependencies` | `extract_environment_dependencies.py` | ✅ |
| 4 | `list_side_effects` | `list_side_effects.py` | ✅ |
| 5 | `analyze_error_handling` | `analyze_error_handling.py` | ✅ |
| 6 | `list_public_api` | `list_public_api.py` | ✅ |
| 7 | `find_test_mapping` | `find_test_mapping.py` | ✅ |
| 8 | `extract_domain_vocabulary` | `extract_domain_vocabulary.py` | ✅ |

## Dependencias nuevas

- `src/pymcp/analyzer_utils.py` - utilidades compartidas (file walking, parse_module, name_from_call, etc.)

## Registro

Todas las tools están registradas en `src/pymcp/tools/__init__.py` (r30-r37).

## Problemas conocidos resueltos

1. **libcst sin `.lineno`**: Esta versión de libcst no expone `lineno`/`col_offset` en los nodos sin usar `MetadataWrapper` + `PositionProvider`. Se resolvió usando `getattr(node, 'lineno', 0)` / `hasattr(node, 'lineno')` en todas las referencias.

2. **`raise_counts` scope**: Variable definida dentro de un bloque `if` pero referenciada fuera. Se movió la inicialización antes del bloque.

3. **Expressões regulares**: Un raw string mal cerrado en `extract_environment_dependencies.py` causaba `re.PatternError`. Corregido.

## Tests de integración

Se verificaron las 8 tools contra el código del propio `pymcp` (47 módulos, 18 clases, 168 funciones). Todas producen output correcto:

- `find_entry_points`: detecta `console_scripts`, `if __name__`, apps web Typer/FastAPI/Flask, corrutinas asyncio
- `list_api_endpoints`: detecta endpoints FastAPI/Flask/Starlette/Django con path, métodos, handler
- `extract_environment_dependencies`: 6 regex patterns, detecta env vars, config files, Pydantic Field(env=...), load_dotenv
- `list_side_effects`: clasifica funciones como FILE_IO, NETWORK, DB, LOG, MUTATION o PURE
- `analyze_error_handling`: encuentra excepciones custom, raise, try/except, bare excepts
- `list_public_api`: analiza `__all__`, `__init__.py` re-exports, top-level públicos
- `find_test_mapping`: mapea imports de tests a módulos productivos
- `extract_domain_vocabulary`: extrae términos del dominio y entidades clave

## Próximos pasos sugeridos

- [ ] Añadir `list_side_effects` y `extract_environment_dependencies` al server de COBOL como herramientas análogas
- [ ] Evaluar si `code_analyzer.py` (existente) necesita fix de compatibilidad con libcst (usa `node.lineno`/`node.col_offset` sin MetadataWrapper)
- [ ] Tests unitarios para cada nueva tool
- [ ] Mejorar rendimiento: cachear parse de archivos entre tools
