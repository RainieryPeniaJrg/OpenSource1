/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Security;

namespace OpenSource1.Blazor.Navigation;

/// <summary>
/// Fuente única de grupos y módulos (Fix-Features A1). Menú, inicio, páginas de grupo, /buscar y la paleta Ctrl+K leen de
/// aquí; <c>RegistroModulosTests</c> comprueba que cada listado con @page está registrado y que cada ruta existe.
/// </summary>
public static class CatalogoModulos
{
    private static readonly string[] Admin = [ApplicationRoles.Administrator];
    private static readonly string[] AdminSupervisor = [ApplicationRoles.Administrator, ApplicationRoles.Supervisor];
    private const string Consultar = ApplicationPolicies.CanConsult;

    public static IReadOnlyList<GrupoModulo> Grupos { get; } =
    [
        new("clientes", "Clientes", IconosModulo.Personas, "Fichas de clientes y su panel de indicadores.", 1),
        new("productos", "Productos", IconosModulo.Cubo, "Catálogo de productos, categorías y panel.", 2),
        new("inventario", "Inventario", IconosModulo.Tabla, "Existencias, almacenes, diarios y movimientos.", 3),
        new("ventas", "Ventas", IconosModulo.Tarjeta, "Cobros, libro de clientes y estado de cuenta.", 4),
        new("facturacion", "Facturación", IconosModulo.Documento, "Borradores, facturas y notas de crédito.", 5),
        new("contabilidad", "Contabilidad", IconosModulo.Libro, "Plan de cuentas, movimientos, balance y costo de inventario.", 6),
        new("reportes", "Reportes", IconosModulo.Grafico, "Reportería y bitácora de actividad.", 7),
        new("configuracion", "Configuración", IconosModulo.Ajustes, "Catálogos auxiliares y parámetros contables.", 8),
        new("administracion", "Administración", IconosModulo.Escudo, "Usuarios, roles y estado de las cuentas.", 9),
    ];

    public static IReadOnlyList<Modulo> Modulos { get; } =
    [
        new("clientes", "clientes", "Clientes", "Fichas, búsqueda, filtros y reportes de clientes.", "/clientes", IconosModulo.Persona, Consultar, null, ["socios", "cliente", "rnc", "cedula"]),
        new("panel-clientes", "clientes", "Panel de clientes", "Indicadores y gráficos de clientes.", "/dashboard/clientes", IconosModulo.Grafico, Consultar, null, ["dashboard", "graficos"]),

        new("productos", "productos", "Productos", "Catálogo con precio, existencia y costo.", "/productos", IconosModulo.Cubo, Consultar, null, ["articulos", "items"]),
        new("categorias-producto", "productos", "Categorías de producto", "Jerarquía de categorías.", "/categorias-producto", IconosModulo.Etiqueta, Consultar, null, ["categoria", "familia"]),
        new("panel-productos", "productos", "Panel de productos", "Indicadores y gráficos de productos.", "/dashboard/productos", IconosModulo.Grafico, Consultar, null, ["dashboard", "graficos"]),

        new("existencias", "inventario", "Existencias", "Existencia por almacén a una fecha.", "/inventario/existencias", IconosModulo.Tabla, Consultar, null, ["stock", "disponible"]),
        new("almacenes", "inventario", "Almacenes", "Almacenes y almacén predeterminado.", "/almacenes", IconosModulo.Lista, Consultar, null, ["bodega", "deposito"]),
        new("diarios-inventario", "inventario", "Diarios de inventario", "Lotes de ajustes y transferencias.", "/diarios-inventario", IconosModulo.Lista, Consultar, null, ["ajuste", "transferencia", "lote"]),
        new("movimientos-producto", "inventario", "Movimientos de producto", "Libro de cantidades por producto.", "/inventario/movimientos-producto", IconosModulo.Lista, Consultar, null, ["kardex", "entradas", "salidas"]),
        new("movimientos-valor", "inventario", "Movimientos de valor", "Libro de costo por producto.", "/inventario/movimientos-valor", IconosModulo.Lista, Consultar, null, ["costo", "valor"]),

        new("cobros", "ventas", "Cobros", "Registro y aplicación de pagos de clientes.", "/cobros", IconosModulo.Tarjeta, Consultar, null, ["pagos", "recibos"]),
        new("movimientos-cliente", "ventas", "Movimientos de cliente", "Libro de clientes con importes pendientes.", "/ventas/movimientos-cliente", IconosModulo.Lista, Consultar, null, ["cxc", "cuentas por cobrar"]),
        new("estado-cuenta", "ventas", "Estado de cuenta (CxC)", "Saldos por cliente a una fecha de corte.", "/ventas/estado-cuenta", IconosModulo.Documento, Consultar, null, ["saldo", "cxc", "antiguedad"]),

        new("borradores-factura", "facturacion", "Borradores de factura", "Facturas de venta en preparación.", "/facturas-venta/borradores", IconosModulo.Documento, Consultar, null, ["factura", "borrador", "venta"]),
        new("facturas", "facturacion", "Facturas", "Facturas de venta posteadas.", "/facturas-venta", IconosModulo.Documento, Consultar, null, ["factura", "venta", "fv"]),
        new("borradores-nota-credito", "facturacion", "Borradores de nota de crédito", "Notas de crédito en preparación.", "/notas-credito-venta/borradores", IconosModulo.Documento, Consultar, null, ["nota de credito", "devolucion"]),
        new("notas-credito", "facturacion", "Notas de crédito", "Notas de crédito posteadas.", "/notas-credito-venta", IconosModulo.Documento, Consultar, null, ["nc", "devolucion"]),

        new("plan-cuentas", "contabilidad", "Plan de cuentas", "Catálogo de cuentas contables.", "/cuentas-contables", IconosModulo.Libro, Consultar, null, ["cuentas", "catalogo"]),
        new("movimientos-contables", "contabilidad", "Movimientos contables", "Libro de movimientos contables.", "/contabilidad/movimientos", IconosModulo.Lista, Consultar, null, ["asientos", "mayor", "diario"]),
        new("balance-comprobacion", "contabilidad", "Balance de comprobación", "Saldos por cuenta a una fecha.", "/contabilidad/balance-comprobacion", IconosModulo.Tabla, Consultar, null, ["balanza"]),
        new("costo-inventario", "contabilidad", "Costo de inventario", "Ajuste y posteo del costo de inventario.", "/contabilidad", IconosModulo.Reloj, Consultar, null, ["costo", "ajuste"]),

        new("reporteria", "reportes", "Reportería", "Reportes PDF y Excel de clientes y productos.", "/reporteria", IconosModulo.Descargar, Consultar, null, ["pdf", "excel", "reporte"]),
        new("reporteria-empresarial", "reportes", "Reportes empresariales", "Ventas, inventario, productos más vendidos y cuentas por cobrar.", "/reporteria/empresarial", IconosModulo.Grafico, Consultar, null, ["ventas", "inventario", "cxc", "pdf", "excel"]),
        new("mensajeria", "reportes", "Mensajería de ventas", "Eventos de venta, entregas y reintentos auditados.", "/integraciones/mensajeria", IconosModulo.Reloj, Consultar, AdminSupervisor, ["eventos", "rabbitmq", "notificaciones", "integraciones"]),
        new("notificaciones", "ventas", "Notificaciones", "Ventas recibidas y lectura personal.", "/notificaciones", IconosModulo.Reloj, Consultar, AdminSupervisor, ["bandeja", "recibidas", "lectura"]),
        new("bitacora", "reportes", "Bitácora", "Registro de actividad del sistema.", "/bitacora", IconosModulo.Reloj, null, AdminSupervisor, ["auditoria", "log", "actividad"]),

        new("terminos-pago", "configuracion", "Términos de pago", "Vencimiento y descuento por pronto pago.", "/terminos-pago", IconosModulo.Calendario, Consultar, null, ["credito", "dias"]),
        new("unidades-medida", "configuracion", "Unidades de medida", "Unidades y decimales de redondeo.", "/unidades-medida", IconosModulo.Ajustes, Consultar, null, ["um", "unidad"]),
        new("grupos-contables", "configuracion", "Grupos contables", "Grupos de negocio, producto, IVA e inventario.", "/grupos-contables", IconosModulo.Ajustes, Consultar, null, ["grupo", "iva", "itbis"]),
        new("grupos-cliente-contable", "configuracion", "Grupos de cliente contable", "Cuenta de CxC por grupo de cliente.", "/grupos-cliente-contable", IconosModulo.Ajustes, Consultar, null, ["cxc", "grupo cliente"]),
        new("setups-contables", "configuracion", "Setups contables", "Cuentas por combinación de grupos.", "/setups-contables", IconosModulo.Ajustes, Consultar, null, ["setup", "configuracion contable"]),
        new("fechas-registro", "configuracion", "Fechas de registro", "Rango de fechas de registro permitidas.", "/admin/fechas-registro", IconosModulo.Calendario, ApplicationPolicies.CanAdministrar, null, ["periodo", "cierre", "fechas"]),
        new("series-numeracion", "configuracion", "Series de numeración", "Series, líneas, último usado y próximo número.", "/series", IconosModulo.Lista, ApplicationPolicies.CanAdministrar, null, ["numeracion", "serie", "prefijo", "correlativo"]),
        new("configuracion-numeracion", "configuracion", "Configuración de numeración", "Serie predeterminada de cada tipo de documento.", "/configuracion/numeracion", IconosModulo.Ajustes, ApplicationPolicies.CanAdministrar, null, ["numeracion", "series por defecto"]),

        new("usuarios", "administracion", "Usuarios", "Cuentas, roles y estado de los usuarios.", "/admin/users", IconosModulo.Personas, null, Admin, ["roles", "cuentas"]),
    ];

    /// <summary>
    /// Rutas que no cuelgan del listado de su módulo pero lo marcan en el menú (Puerta C): el alta de una factura o de una
    /// nota de crédito crea un BORRADOR, así que marca los borradores y no el listado de documentos posteados (que por
    /// prefijo ganaría). Se comparan como prefijo por segmentos, igual que <see cref="Modulo.Ruta"/>.
    /// </summary>
    public static IReadOnlyDictionary<string, string> RutasAsociadas { get; } = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
    {
        ["/facturas-venta/nueva"] = "borradores-factura",
        ["/notas-credito-venta/nueva"] = "borradores-nota-credito",
    };
}
