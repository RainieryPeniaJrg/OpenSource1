/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Data;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.FacturasVenta.Borradores;
using OpenSource1.Application.Features.FacturasVenta.Calculo;
using OpenSource1.Application.Services.Clientes;
using OpenSource1.Application.Services.Contabilidad;
using OpenSource1.Application.Services.Inventario;
using OpenSource1.Application.Services.Registro;
using OpenSource1.Core.Common;
using OpenSource1.Core.Entities;
using OpenSource1.Core.Entities.Contabilidad;
using OpenSource1.Core.Entities.Ventas;
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.FacturasVenta.Posteo;

/// <summary>
/// Motor de posteo de facturas de venta (spec 6.5 con las desviaciones de la Fase 6). Todo ocurre en UNA transacción de
/// <see cref="IUnitOfWork"/> (EF y Dapper comparten la conexión): un <c>Result</c> fallido o una excepción deshacen TODO, incluido
/// el número de la serie de registro del borrador (tipo <c>FacturaVenta</c>), que así nunca deja huecos.
/// <list type="number">
/// <item>Bloqueo del borrador (<c>FOR UPDATE</c>) y de sus líneas: dos posteos del mismo borrador se serializan y el segundo lo
/// ve ya <c>Posteada</c> (409 <c>factura_borrador.posteada.conflicto</c>). Un borrador Abierta o Liberada se puede postear: liberar
/// es una revisión opcional, no un requisito.</item>
/// <item>Bloqueo compartido de los socios vender-a y facturar-a (contra su borrado concurrente) y de los productos (orden único,
/// antes de revalidarlos: el factor y la unidad base no pueden cambiar hasta el commit).</item>
/// <item>Revalidación contra el estado ACTUAL (socios, término, productos, almacenes, unidades y factor congelado, cuentas de
/// líneas CuentaContable, IVA coherente, fecha de registro permitida — Task 8.5) y <b>derivación de TODAS las cuentas</b> (CxC, Ventas, IVA, inventario) antes de
/// escribir nada: cualquier fallo devuelve todos los errores (con el número de línea) sin haber intentado un solo INSERT.</item>
/// <item>IVA agrupado (<see cref="CalculadoraIvaFactura"/>).</item>
/// <item>Número de la serie de registro del borrador (revalidada: tipo <c>FacturaVenta</c> y activa, error en <c>SerieRegistroId</c>
/// sin escribir nada; si la línea alcanza su número de aviso, el resultado trae la advertencia), salidas de inventario (Venta),
/// movimiento de cliente (facturar-a), asiento contable y, al final, el documento posteado con su <c>RegistroContableId</c> (sin
/// UPDATE de la factura). El borrador queda <c>Posteada</c>, enlazado a la factura (<c>FacturaVentaNumero</c>) y de solo lectura,
/// con sus líneas.</item>
/// <item>Total 0 (Task 8.4: todas las líneas al 100 % de descuento, un regalo): se postea el documento (líneas y líneas de IVA de
/// base 0) y sale el inventario, pero NO hay movimiento de cliente ni asiento (<c>RegistroContableId</c> null, número
/// de asiento sin consumir). Las demás validaciones y derivaciones (CxC, Ventas, IVA, inventario) se exigen igual.</item>
/// </list>
/// <para>
/// Orden GLOBAL de locks: borrador → líneas → socios (compartido) → productos (ordenados) → serie de registro (<c>FOR SHARE</c>) y su
/// línea (<c>FOR UPDATE</c>) →
/// almacenes (compartidos, dentro de <see cref="IRegistroMovimientosInventario.RegistrarAsync"/>) → cuentas (<c>FOR SHARE</c>,
/// orden de Id, dentro de <see cref="IRegistroContable"/>) → libro contable (advisory lock <c>libro-contable</c>) → serie de
/// asientos y su línea.
/// </para>
/// </summary>
public sealed class PostearFacturaVentaCommandHandler(
    IUnitOfWork unitOfWork,
    IFacturaVentaBorradorBloqueoService borradorBloqueo,
    IPosteoFacturaVentaDatos datos,
    IConversionUnidadMedidaService conversion,
    IDerivadorCuentas derivador,
    IRegistroMovimientosInventario registroInventario,
    IRegistroMovimientosCliente registroClientes,
    IRegistroContable registroContable,
    IGeneradorNumeroDocumento generadorNumero,
    IUsuarioActual usuario,
    IValidadorFechaRegistro validadorFecha)
    : IRequestHandler<PostearFacturaVentaCommand, Result<ResultadoPosteoFactura>>
{
    public async Task<Result<ResultadoPosteoFactura>> Handle(PostearFacturaVentaCommand request, CancellationToken cancellationToken)
    {
        if (unitOfWork.HayTransaccionActiva)
            throw new InvalidOperationException("PostearFacturaVenta debe ejecutarse fuera de otra transacción: garantiza su propia atomicidad.");
        await using var transaction = await unitOfWork.BeginTransactionAsync(cancellationToken);
        var core = new PosteoFacturaVentaNucleo(unitOfWork, borradorBloqueo, datos, conversion, derivador,
            registroInventario, registroClientes, registroContable, generadorNumero, usuario, validadorFecha);
        var correlation = System.Diagnostics.Activity.Current?.TraceId.ToString() ?? Guid.NewGuid().ToString("N");
        var result = await core.EjecutarAsync(request.FacturaVentaBorradorId, correlation, cancellationToken);
        if (result.EsFallo) return Result<ResultadoPosteoFactura>.Fallo(result);
        await unitOfWork.CommitAsync(cancellationToken);
        return Result<ResultadoPosteoFactura>.Exito(result.Valor.Resultado);
    }
}
