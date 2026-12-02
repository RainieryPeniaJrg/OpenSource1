"""Refresh the explicit UI inventory; never infer runtime acceptance."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESTINATION = ROOT / 'docs/entregable-parte-3/matriz-ui.json'
BASELINE = ROOT / 'docs/superpowers/analysis/2026-11-12-parte3-inventario.json'
FAMILIES = {
    'acceso': 'Login Register ForgotPassword ResetPassword ChangePassword',
    'inicio-modulos-busqueda': 'Home ModuloGrupo Buscar',
    'dashboards': 'ClientesDashboard ProductosDashboard',
    'maestros': 'AlmacenEditor Almacenes CategoriaProductoEditor CategoriasProducto ClienteDetail ClienteEditor ClienteNew Clientes ProductoDetail ProductoEditor ProductoNew Productos TerminoPagoEditor TerminosPago UnidadMedidaEditor UnidadesMedida',
    'contabilidad-configuracion': 'BalanceComprobacion ContabilidadInicio CuentaContableEditor CuentasContables GrupoClienteContableEditor GrupoContableEditor GruposClienteContable GruposContables MovimientosContables SetupsContables ConfiguracionNumeracion SerieFicha SerieNueva Series',
    'administracion': 'Bitacora FechasRegistroPermitidas UserManagement UserProfile UsuarioNuevo',
    'inventario': 'DiarioInventarioLote DiariosInventario Existencias LoteDiarioEditor MovimientosProducto MovimientosValor',
    'ventas-documentos': 'FacturaVentaBorrador FacturaVentaBorradorCabecera FacturaVentaNueva FacturasVenta FacturasVentaBorradores NotaCreditoBorradorCabecera NotaCreditoNueva NotaCreditoVentaBorrador NotasCreditoVenta NotasCreditoVentaBorradores',
    'cuentas-por-cobrar': 'CobroNuevo Cobros EstadoCuenta MovimientosCliente',
    'reportes': 'Reporteria ReporteriaEmpresarial',
    'mensajeria': 'Mensajeria',
    'estados-sistema': 'AccessDenied Error NotFound',
    'documento-compartido': 'SerieCabeceraCampos',
}
BY_STEM = {stem: family for family, stems in FAMILIES.items() for stem in stems.split()}


def generate():
    baseline = json.loads(BASELINE.read_text())
    old = json.loads(DESTINATION.read_text()) if DESTINATION.exists() else {'routes': [], 'auxiliary_pages': []}
    previous = {(x['file'], x.get('route')): x for x in old['routes'] + old.get('auxiliary_pages', [])}
    rows, auxiliary = [], []
    for source in sorted((ROOT / 'src/OpenSource1.Blazor/Components/Pages').glob('*.razor')):
        if source.stem not in BY_STEM:
            raise ValueError('unclassified_page: ' + source.stem)
        text = source.read_text(encoding='utf-8-sig')
        relative = source.relative_to(ROOT).as_posix()
        patterns = re.findall(r'^\s*@page\s+"([^"]+)"', text, re.M)
        for route in patterns or [None]:
            prior = previous.get((relative, route), {})
            row = {
                'route': route, 'file': relative, 'family': BY_STEM[source.stem],
                'status': prior.get('status', 'inventariado_pendiente_validacion'),
                'reason': prior.get('reason', 'Conservar contrato SSR; revisión por ruta aún no aceptada.'),
                'scenario': prior.get('scenario', []), 'evidence': prior.get('evidence', []),
                'alias_of': '/clientes/nuevo' if route == '/clientes/new' else '/productos/nuevo' if route == '/productos/new' else None,
                'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                'source_indicators': {
                    'shared_toolbar': '<PageToolbar' in text, 'shared_form': '<EntityFormPage' in text,
                    'table_count': len(re.findall(r'<table\b', text)),
                    'form_count': len(re.findall(r'<(?:EditForm|form)\b', text)),
                    'interactive_directive': bool(re.search(r'^\s*@rendermode\b', text, re.M)),
                },
            }
            (rows if route is not None else auxiliary).append(row)
    expected = {(x['file'], route) for x in baseline['pages'] for route in x['routes']}
    actual = {(x['file'], x['route']) for x in rows}
    if expected - actual:
        raise ValueError('baseline_routes_missing: ' + repr(sorted(expected - actual)))
    if len(actual) != len(rows):
        raise ValueError('duplicate_route_records')
    value = {
        'schema_version': 1, 'scope': 'Inventario explícito; no es una certificación de pruebas ni de accesibilidad.',
        'baseline_route_count': len(expected), 'route_count': len(rows),
        'page_file_count': len({x['file'] for x in rows + auxiliary}),
        'routes': rows, 'auxiliary_pages': auxiliary,
    }
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    DESTINATION.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    return value


if __name__ == '__main__':
    result = generate()
    print(json.dumps({key: result[key] for key in ('baseline_route_count', 'route_count', 'page_file_count')}))
# Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.
# 
# All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
